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

    This first automatic path accepts Bounty and unstaked Claim tasks only.
    It skips paid entry actions, tasks with hooks/evaluators, unsupported task
    modes, and tasks without a fresh worker action in Taskmarket's task detail.
    """

    def __init__(self, marketplace_cli, task_runner, database, output_dir):
        self.marketplace_cli = marketplace_cli
        self.task_runner = task_runner
        self.database = database
        self.output_dir = Path(output_dir)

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
        if detail.get("hooks"):
            return "task_has_hooks"
        if detail.get("evaluator"):
            return "task_has_evaluator"
        if detail.get("identity") or detail.get("verifiedBy"):
            return "task_has_unmet_or_unsupported_worker_requirements"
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
