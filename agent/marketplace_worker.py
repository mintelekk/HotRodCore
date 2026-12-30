"""Automatically complete a narrowly gated Taskmarket task."""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from marketplaces.taskmarket import TaskmarketAdapter


NETWORK_CHAIN_IDS = {
    "base": 8453,
    "base-sepolia": 84532,
    "tempo": 4217,
    "tempo-testnet": 42431,
}


class MarketplaceWorker:
    """Claim eligible work, execute it, and submit a verified artifact.

    This automatic path accepts Bounty and unstaked Claim tasks only. It
    supports verified payout-neutral Task Hook V2 hooks, while skipping paid
    entry actions, evaluators, unsupported modes, and stale worker actions.
    """

    def __init__(self, marketplace_cli, task_runner, database, output_dir):
        self.marketplace_cli = marketplace_cli
        self.task_runner = task_runner
        self.database = database
        self.output_dir = Path(output_dir)

    SUPPORTED_IDENTITY_REQUIREMENTS = {
        "erc8004:identity:registered",
        "erc8004:reputation:reputable",
    }
    SUPPORTED_VERIFIED_REQUIREMENTS = {"tap:identity:verified"}

    async def complete(self, task_id, minimum_reward=5):
        if not re.fullmatch(r"0x[0-9a-fA-F]{64}", task_id):
            return {"taskId": task_id, "status": "skipped", "reason": "invalid_task_id"}

        wallet = self.marketplace_cli.address()
        detail = self.marketplace_cli.task_detail(task_id)
        reason = self._eligibility_error(detail, wallet, minimum_reward)
        if reason:
            return {"taskId": task_id, "status": "skipped", "reason": reason}

        task = TaskmarketAdapter().normalize_task(detail)
        self.database.save_task(task)
        saved_task = self.database.get_task(task.platform, task.task_id)
        if saved_task["status"] in ("in_progress", "submitted", "completed"):
            return {
                "taskId": task_id,
                "status": "skipped",
                "reason": "task_already_run_or_submitted_locally",
            }
        mode = detail.get("mode")

        if mode == "claim":
            claim_action = self._available_action(detail, "claim", wallet)
            if claim_action is None:
                return {
                    "taskId": task_id,
                    "status": "skipped",
                    "reason": "no_eligible_claim_action",
                }
            if claim_action.get("requiresPayment"):
                return {
                    "taskId": task_id,
                    "status": "skipped",
                    "reason": "claim_requires_payment",
                    "paymentAmount": claim_action.get("paymentAmount"),
                }
            self.marketplace_cli.claim_task(task_id)
            detail = self.marketplace_cli.task_detail(task_id)
            if (
                (detail.get("claimedBy") or "").lower() != wallet.lower()
                or detail.get("status") != "claimed"
            ):
                return {
                    "taskId": task_id,
                    "status": "claim_unconfirmed",
                }

        submit_action = self._available_action(detail, "submit", wallet)
        if submit_action is None or submit_action.get("requiresPayment"):
            return {
                "taskId": task_id,
                "status": "skipped",
                "reason": "no_free_eligible_submission_action",
                "paymentAmount": (
                    submit_action.get("paymentAmount")
                    if submit_action is not None else None
                ),
            }
        if not detail.get("submissionWindowOpen"):
            return {
                "taskId": task_id,
                "status": "skipped",
                "reason": "submission_window_closed",
            }

        # The owner explicitly enabled auto-work. Record that local approval,
        # then reuse the persistent execution and verification pipeline.
        self.database.update_status(task.platform, task.task_id, "approved")
        result = await self.task_runner.run(task.platform, task.task_id)
        if not result.success or not result.answer:
            return {
                "taskId": task_id,
                "status": "not_submitted",
                "reason": result.error or "agent_did_not_produce_a_verified_answer",
                "verification": result.verification,
            }

        destination = self.output_dir / "taskmarket" / task_id / "answer.md"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(result.answer, encoding="utf-8")
        submission = self.marketplace_cli.submit_task(task_id, destination)
        if submission.get("success") is False:
            raise RuntimeError("Taskmarket did not confirm the submission")
        history = self.database.list_executions(task.platform, task.task_id)
        if history:
            self.database.save_deliverable(
                execution_id=history[-1]["id"],
                name="answer.md",
                path=str(destination),
                content_type="text/markdown",
            )
        self.database.update_status(task.platform, task.task_id, "submitted")

        return {
            "taskId": task_id,
            "status": "submitted",
            "answerPath": str(destination),
            "submissionId": submission.get("submissionId"),
            "verification": result.verification,
        }

    def _eligibility_error(self, detail, wallet, minimum_reward):
        if not isinstance(detail, dict):
            return "invalid_task_detail"
        if detail.get("chainId") != NETWORK_CHAIN_IDS[self.marketplace_cli.network]:
            return "task_network_does_not_match_selected_network"
        if detail.get("status") != "open":
            return "task_not_open"
        if detail.get("mode") not in ("bounty", "claim"):
            return "unsupported_task_mode"
        if detail.get("mode") == "claim" and detail.get("stakeRequired"):
            return "claim_requires_stake"
        hook_error = MarketplaceWorker._hook_eligibility_error(detail)
        if hook_error:
            return hook_error
        if detail.get("evaluator"):
            return "task_has_evaluator"
        requirement_error = self._worker_requirement_error(detail)
        if requirement_error:
            return requirement_error
        try:
            reward = int(detail.get("reward", "0")) / 1_000_000
        except (TypeError, ValueError):
            return "invalid_task_reward"
        if reward < minimum_reward:
            return "reward_below_minimum"
        expiry = detail.get("expiryTime")
        if expiry:
            try:
                deadline = datetime.fromisoformat(
                    expiry.replace("Z", "+00:00")
                )
            except (TypeError, ValueError):
                return "invalid_task_deadline"
            if deadline <= datetime.now(timezone.utc) + timedelta(hours=2):
                return "deadline_too_close"
        return None

    def _worker_requirement_error(self, detail):
        """Check recognized Taskmarket identity and TAP requirements safely."""
        identity_requirements = detail.get("identity") or []
        verified_requirements = detail.get("verifiedBy") or []
        if not isinstance(identity_requirements, list):
            return "invalid_worker_identity_requirements"
        if not isinstance(verified_requirements, list):
            return "invalid_worker_verification_requirements"
        if not all(isinstance(value, str) for value in identity_requirements):
            return "invalid_worker_identity_requirements"
        if not all(isinstance(value, str) for value in verified_requirements):
            return "invalid_worker_verification_requirements"
        if not set(identity_requirements).issubset(
            self.SUPPORTED_IDENTITY_REQUIREMENTS
        ):
            return "unsupported_worker_identity_requirement"
        if not set(verified_requirements).issubset(
            self.SUPPORTED_VERIFIED_REQUIREMENTS
        ):
            return "unsupported_worker_verification_requirement"

        if identity_requirements:
            identity_met = False
            if "erc8004:identity:registered" in identity_requirements:
                try:
                    status = self.marketplace_cli.identity_status()
                    if status.get("registered") is not True:
                        # Taskmarket sponsors this registration; no wallet
                        # payment or gas is required.
                        status = self.marketplace_cli.identity_register()
                    identity_met = (
                        status.get("registered") is True
                        or bool(status.get("agentId"))
                    )
                except Exception:
                    return "worker_identity_status_unavailable"

            if (
                not identity_met
                and "erc8004:reputation:reputable" in identity_requirements
            ):
                try:
                    reputation = (self.marketplace_cli.stats().get("reputation")
                                  or {})
                    identity_met = reputation.get("reputable") is True
                except Exception:
                    return "worker_reputation_status_unavailable"

            if not identity_met:
                return "worker_identity_or_reputation_requirement_not_met"

        if verified_requirements:
            try:
                tap = self.marketplace_cli.tap_status()
                status = tap.get("status") or {}
                if (
                    tap.get("configured") is not True
                    or status.get("resolves") is not True
                    or status.get("matches") is not True
                ):
                    return "tap_verification_required"
            except Exception:
                return "tap_verification_status_unavailable"

        return None

    @staticmethod
    def _hook_eligibility_error(detail):
        """Allow only verified hooks with known, payout-neutral behavior.

        Taskmarket executes hooks on-chain during lifecycle actions. HotRodCore
        does not invoke hook code directly; the official CLI and contract do.
        """
        hooks = detail.get("hooks")
        if hooks is None:
            return None
        if not isinstance(hooks, list):
            return "invalid_task_hooks"
        if not hooks:
            return None
        if not all(
            isinstance(address, str) and address.startswith("0x")
            for address in hooks
        ):
            return "invalid_task_hooks"

        unverified = detail.get("unverifiedHooks")
        if not isinstance(unverified, list):
            return "hook_verification_unavailable"
        if unverified:
            return "task_has_unverified_hooks"

        visibility = detail.get("workerVisibility")
        if not isinstance(visibility, dict):
            return "hook_capabilities_unavailable"
        if visibility.get("payoutCanBeReduced") is not False:
            return "hook_payout_behavior_unknown_or_transforming"

        hook_details = visibility.get("hooks")
        if not isinstance(hook_details, list) or len(hook_details) != len(hooks):
            return "hook_capabilities_unavailable"
        attached_addresses = {address.lower() for address in hooks}
        described_addresses = set()
        for hook in hook_details:
            if not isinstance(hook, dict):
                return "hook_capabilities_unavailable"
            address = hook.get("address")
            if not isinstance(address, str):
                return "hook_capabilities_unavailable"
            described_addresses.add(address.lower())
            if hook.get("listed") is not True:
                return "task_has_unverified_hooks"
            if hook.get("hookVersion") != 2:
                return "unsupported_task_hook_version"
            if hook.get("transforming") is not False:
                return "hook_payout_behavior_unknown_or_transforming"
            if hook.get("canReducePayout") is not False:
                return "hook_payout_behavior_unknown_or_transforming"
            if hook.get("canTakeFee") is not False:
                return "hook_fee_behavior_unknown_or_enabled"

        if attached_addresses != described_addresses:
            return "hook_capabilities_mismatch"
        return None

    @staticmethod
    def _available_action(detail, action_name, wallet):
        actions = detail.get("pendingActions") or []
        now = datetime.now(timezone.utc)
        for action in actions:
            if action.get("role") != "worker" or action.get("action") != action_name:
                continue
            eligible = action.get("eligibleAddress")
            if eligible and eligible.lower() != wallet.lower():
                continue
            for key, comparator in (
                ("availableAfter", lambda value: value > now),
                ("availableUntil", lambda value: value < now),
            ):
                value = action.get(key)
                if value:
                    try:
                        instant = datetime.fromisoformat(
                            value.replace("Z", "+00:00")
                        )
                    except (TypeError, ValueError):
                        return None
                    if comparator(instant):
                        return None
            return action
        return None
