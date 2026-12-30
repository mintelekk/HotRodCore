from dotenv import load_dotenv

load_dotenv()

from agent.capabilities import CapabilityRegistry
import argparse
import asyncio
import json
import logging

import httpx

from marketplaces.taskmarket import TaskmarketAdapter
from agent.evaluator import TaskEvaluator
from agent.llm_client import LLMClient
from agent.ranker import OpportunityRanker
from agent.models.local_llm import LocalLLM
from agent.task_runner import PersistentTaskRunner
from agent.tool_agent import ToolAgent
from agent.marketplace_worker import MarketplaceWorker, NETWORK_CHAIN_IDS
from database.database import TaskDatabase
from execution.tools import (
    CalculatorTool,
    FetchSourceTool,
    ImageGenerationTool,
    PublishContentTool,
    ToolRegistry,
    WebResearchTool,
)
from execution.tools.python_executor import PythonExecutorTool
from marketplaces.taskmarket_cli import TaskmarketCLI, SUPPORTED_NETWORKS


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)

logger = logging.getLogger(__name__)


def canonical_platform(platform):
    """Normalize known platform names to the values stored in the database."""
    if platform.strip().lower() == "taskmarket":
        return "Taskmarket"
    return platform


def build_tool_registry():
    registry = ToolRegistry()
    for tool in (
        CalculatorTool(),
        PythonExecutorTool(),
        WebResearchTool(),
        FetchSourceTool(),
        ImageGenerationTool(),
        PublishContentTool(),
    ):
        registry.register(tool)
    return registry


class DeveloperOrchestrator:
    """Coordinates marketplace discovery, evaluation, and ranking."""

    def __init__(self, network=None):
        chain_id = NETWORK_CHAIN_IDS.get(network) if network else None
        self.marketplace = TaskmarketAdapter(chain_id=chain_id)
        self.evaluator = TaskEvaluator()
        self.llm_client = LLMClient(timeout=300)
        self.ranker = OpportunityRanker()
        self.database = TaskDatabase()
	# Capabilities available to the AI developer.
        self.capability_registry = CapabilityRegistry()
        self.capabilities = self.capability_registry.get_profile()
    async def discover_tasks(self, limit=5):
        """Retrieve tasks from the marketplace."""

        self.marketplace.limit = limit

        logger.info("Discovering Taskmarket opportunities...")

        tasks = await self.marketplace.fetch_tasks()

        logger.info("Retrieved %s tasks", len(tasks))

        return tasks

    async def process_task(self, task):
        """Evaluate and persist an individual task."""

        # Step 1: Save marketplace task.
        self.database.save_task(task)

        # Step 2: Run deterministic Python evaluation.
        python_evaluation = self.evaluator.evaluate(task)

        self.database.record_evaluation(
            task.platform,
            python_evaluation,
        )

        logger.info(
            "Python evaluation for %s: %s/100",
            task.task_id,
            python_evaluation.score,
        )

        # Step 3: Ask local Qwen to evaluate the task.
        try:
            logger.info(
                "Sending task %s to Qwen...",
                task.task_id,
            )

            llm_assessment = await self.llm_client.assess_task(
                task,
                self.capabilities,
	    )
            # Step 4: Combine Python and LLM assessments.
            ranking = self.ranker.rank(
                python_evaluation,
                llm_assessment,
            )

            # Step 5: Save hybrid ranking.
            self.database.record_hybrid_ranking(
                task.platform,
                ranking,
            )

            logger.info(
                "Hybrid ranking for %s: %s/100",
                task.task_id,
                ranking.combined_score,
            )

            return ranking

        except Exception:
            logger.exception(
                "LLM assessment failed for task %s",
                task.task_id,
            )

            # Preserve the Python evaluation even if Qwen fails.
            return None

    async def run(self, limit=5, exclude_task_ids=None):
        """Execute the complete discovery and evaluation workflow."""

        tasks = await self.discover_tasks(limit)
        excluded_task_ids = set(exclude_task_ids or ())
        if excluded_task_ids:
            tasks = [
                task for task in tasks
                if task.task_id not in excluded_task_ids
            ]

        fresh_rankings = {}

        for index, task in enumerate(tasks, start=1):
            print(
                f"\nProcessing task {index}/{len(tasks)}: "
                f"{task.title}"
            )

            try:
                ranking = await self.process_task(task)

                fresh_rankings[
                    (task.platform, task.task_id)
                ] = ranking

            except Exception:
                logger.exception(
                    "Failed to process task %s",
                    task.task_id,
                )

	# Retrieve only tasks processed during this run.
        results = [
            self.database.get_task(task.platform, task.task_id)
            for task in tasks
        ]

        results = [
            task for task in results
            if task is not None
        ]
        self.display_results(
            results,
            fresh_rankings,
        )
        for task in results:
            key = (task["platform"], task["task_id"])
            if key not in fresh_rankings:
                continue
            ranking = fresh_rankings[key]
            task["recommended"] = bool(
                ranking is not None and ranking.recommended
            )
            task["technical_fit"] = bool(
                ranking is not None and ranking.technical_fit
            )
            task["combined_score"] = (
                ranking.combined_score if ranking is not None else None
            )
        return results

    @staticmethod
    def display_results(tasks, fresh_rankings=None):
        """Display marketplace opportunities ranked by hybrid score."""

        fresh_rankings = fresh_rankings or {}

        print("\n" + "=" * 70)
        print("AUTONOMOUS DEVELOPER - HYBRID OPPORTUNITY REPORT")
        print("=" * 70)

        if not tasks:
            print("No evaluated tasks found.")
            return

        # Sort using combined scores where available.
        tasks = sorted(
            tasks,
            key=lambda task: (
                task["combined_score"]
                if task["combined_score"] is not None
                else task["score"] or 0
            ),
            reverse=True,
        )

        for task in tasks:

            task_key = (
                task["platform"],
                task["task_id"],
            )

            # Avoid presenting an old ranking as a fresh assessment
            # if the current Qwen request failed.
            if task_key in fresh_rankings:
                ranking = fresh_rankings[task_key]
            else:
                ranking = None

            if ranking is not None:
                combined_score = ranking.combined_score

                if ranking.requires_review:
                    status = "REVIEW REQUIRED"
                elif ranking.recommended:
                    status = "RECOMMENDED"
                else:
                    status = "NOT RECOMMENDED"

                python_score = ranking.python_score
                llm_score = ranking.llm_score

            elif task_key in fresh_rankings:
                combined_score = None
                python_score = task["python_score"]
                llm_score = None
                status = "PYTHON ONLY - LLM FAILED"

            else:
                combined_score = task["combined_score"]
                python_score = task["python_score"]
                llm_score = task["llm_score"]

                if task["requires_review"]:
                    status = "REVIEW REQUIRED"
                elif task["recommended"]:
                    status = "RECOMMENDED"
                elif combined_score is not None:
                    status = "NOT RECOMMENDED"
                else:
                    status = "PYTHON ONLY"

            print("\n" + "-" * 70)
            print(f"[{status}]")

            print(f"Title: {task['title']}")
            print(
                f"Reward: {task['reward']} "
                f"{task['currency']}"
            )

            print(f"Platform: {task['platform']}")

            print(
                f"Python score: "
                f"{python_score}/100"
            )

            if llm_score is not None:
                print(f"Qwen score: {llm_score}/100")

            if combined_score is not None:
                print(
                    f"Combined score: "
                    f"{combined_score}/100"
                )

            print(
                f"Matched skills: "
                f"{task['matched_skills']}"
            )

            if ranking is not None:
                print(
                    f"Missing skills: "
                    f"{ranking.missing_skills}"
                )

                if ranking.reasons:
                    print(f"Reasons: {ranking.reasons}")

            elif task_key not in fresh_rankings:
                print(
                    f"Missing skills: "
                    f"{task['missing_skills']}"
                )

            if task["task_url"]:
                print(f"Task URL: {task['task_url']}")

        print("\n" + "=" * 70)
        print(f"Total evaluated tasks: {len(tasks)}")

        print(
            "Discovery and ranking are complete; no marketplace action was taken."
        )

        print("=" * 70)


async def main():
    parser = argparse.ArgumentParser(
        description="Autonomous Developer Orchestrator"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Maximum number of marketplace tasks to retrieve",
    )

    task_actions = parser.add_mutually_exclusive_group()
    task_actions.add_argument(
        "--approve-task",
        nargs=2,
        metavar=("PLATFORM", "TASK_ID"),
        help="Approve a saved task for local agent execution",
    )
    task_actions.add_argument(
        "--execute-task",
        nargs=2,
        metavar=("PLATFORM", "TASK_ID"),
        help="Execute an already approved task and save its deliverable",
    )
    task_actions.add_argument(
        "--task-history",
        nargs=2,
        metavar=("PLATFORM", "TASK_ID"),
        help="Show saved execution attempts, logs, checks, and deliverables",
    )
    task_actions.add_argument(
        "--retry-auto-task",
        metavar="TASK_ID",
        help="Close a stale local attempt and retry one Taskmarket task",
    )
    task_actions.add_argument(
        "--auto-work",
        action="store_true",
        help="Find and complete up to --max-auto-tasks qualifying Taskmarket jobs",
    )
    parser.add_argument(
        "--continuous",
        action="store_true",
        help="Run automatic work in repeated cycles until stopped with Ctrl+C",
    )

    parser.add_argument(
        "--network",
        choices=sorted(SUPPORTED_NETWORKS),
        help="Taskmarket network for wallet commands",
    )
    parser.add_argument(
        "--minimum-reward",
        type=float,
        default=5.0,
        help="Minimum token reward for --auto-work (default: 5)",
    )
    parser.add_argument(
        "--max-auto-tasks",
        type=int,
        default=5,
        help="Maximum jobs to claim and submit in one --auto-work run (default: 5)",
    )
    parser.add_argument(
        "--poll-interval",
        type=int,
        default=900,
        help="Seconds between discovery cycles in --continuous mode (default: 900)",
    )
    wallet_actions = parser.add_mutually_exclusive_group()
    wallet_actions.add_argument(
        "--wallet-balance",
        action="store_true",
        help="Show the Taskmarket wallet balance",
    )
    wallet_actions.add_argument(
        "--withdrawal-address",
        action="store_true",
        help="Show the registered payout destination",
    )
    wallet_actions.add_argument(
        "--set-withdrawal-address",
        metavar="ADDRESS",
        help="Set the one-time payout destination for this network",
    )
    wallet_actions.add_argument(
        "--withdraw",
        metavar="AMOUNT",
        help="Transfer tokens to the registered payout destination",
    )

    args = parser.parse_args()

    if args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.minimum_reward < 0:
        parser.error("--minimum-reward cannot be negative")
    if args.max_auto_tasks < 1:
        parser.error("--max-auto-tasks must be at least 1")
    if args.poll_interval < 30:
        parser.error("--poll-interval must be at least 30 seconds")
    if args.continuous and not args.network:
        parser.error("--continuous requires --network")
    if args.continuous and any((
        args.approve_task,
        args.execute_task,
        args.task_history,
        args.retry_auto_task,
    )):
        parser.error("--continuous can only be combined with --auto-work")

    wallet_action_requested = any((
        args.wallet_balance,
        args.withdrawal_address,
        args.set_withdrawal_address,
        args.withdraw,
    ))
    task_action_requested = any((
        args.approve_task,
        args.execute_task,
        args.task_history,
        args.retry_auto_task,
        args.auto_work,
        args.continuous,
    ))
    if wallet_action_requested and task_action_requested:
        parser.error("Choose either a task action or a wallet action")
    if wallet_action_requested and not args.network:
        parser.error("Wallet actions require --network")
    if args.auto_work and not args.network:
        parser.error("--auto-work requires --network")
    if args.retry_auto_task and not args.network:
        parser.error("--retry-auto-task requires --network")

    try:
        if wallet_action_requested:
            wallet = TaskmarketCLI(args.network)
            if args.wallet_balance:
                data = wallet.wallet_balance()
            elif args.withdrawal_address:
                data = wallet.withdrawal_address()
            elif args.set_withdrawal_address:
                data = wallet.set_withdrawal_address(
                    args.set_withdrawal_address
                )
                print(
                    "Taskmarket shows the account recovery code only once. "
                    "Save it securely before closing this output."
                )
            else:
                data = wallet.withdraw(args.withdraw)
            print(json.dumps(data, indent=2))
            return

        if args.retry_auto_task:
            database = TaskDatabase()
            recovered = database.recover_interrupted_execution(
                "Taskmarket", args.retry_auto_task
            )
            if recovered:
                logger.warning(
                    "Closed stale local attempt for task %s before retry",
                    args.retry_auto_task,
                )
            registry = build_tool_registry()
            agent = ToolAgent(LocalLLM(), registry)
            runner = PersistentTaskRunner(agent, database)
            worker = MarketplaceWorker(
                marketplace_cli=TaskmarketCLI(args.network),
                task_runner=runner,
                database=database,
                output_dir="deliverables",
            )
            outcome = await worker.complete(
                args.retry_auto_task,
                minimum_reward=args.minimum_reward,
            )
            print(json.dumps(outcome, indent=2, default=str))
            return

        if args.auto_work or args.continuous:
            orchestrator = DeveloperOrchestrator(network=args.network)
            registry = build_tool_registry()
            agent = ToolAgent(LocalLLM(), registry)
            database = TaskDatabase()
            runner = PersistentTaskRunner(agent, database)
            worker = MarketplaceWorker(
                marketplace_cli=TaskmarketCLI(args.network),
                task_runner=runner,
                database=database,
                output_dir="deliverables",
            )
            cycle = 0
            try:
                while True:
                    cycle += 1
                    logger.info("Starting auto-work cycle %s", cycle)
                    try:
                        stored_tasks = (
                            database.list_tasks()
                            if args.continuous else []
                        )
                        previously_ranked_ids = {
                            task["task_id"] for task in stored_tasks
                            if task["platform"] == "Taskmarket"
                            and (
                                task.get("evaluated_at") is not None
                                or task.get("combined_score") is not None
                            )
                        }
                        attempted_task_ids = (
                            database.list_task_ids_with_executions("Taskmarket")
                            if args.continuous else set()
                        )
                        candidates = await orchestrator.run(
                            args.limit,
                            exclude_task_ids=previously_ranked_ids,
                        )
                        if args.continuous:
                            candidates.extend(
                                task for task in stored_tasks
                                if task["platform"] == "Taskmarket"
                                and (
                                    task.get("combined_score") is not None
                                    or task.get("score") is not None
                                )
                                and task["task_id"] not in attempted_task_ids
                                and task.get("status") not in (
                                    "in_progress", "submitted", "completed",
                                )
                            )
                        candidates = [
                            task for task in candidates
                            if (
                                task.get("combined_score") is not None
                                or task.get("score") is not None
                            )
                            and task.get("reward") is not None
                            and float(task["reward"]) >= args.minimum_reward
                        ]
                        candidates.sort(
                            key=lambda task: (
                                task.get("combined_score")
                                if task.get("combined_score") is not None
                                else task.get("score") or 0
                            ),
                            reverse=True,
                        )
                        outcomes = []
                        submitted_count = 0
                        seen_task_ids = set()
                        for task in candidates:
                            task_id = task["task_id"]
                            if task_id in seen_task_ids:
                                continue
                            seen_task_ids.add(task_id)
                            if submitted_count >= args.max_auto_tasks:
                                break
                            try:
                                outcome = await worker.complete(
                                    task_id,
                                    minimum_reward=args.minimum_reward,
                                )
                            except Exception as error:
                                logger.exception(
                                    "Auto-work failed for task %s; trying the next ranked task",
                                    task_id,
                                )
                                outcome = {
                                    "taskId": task_id,
                                    "status": "error",
                                    "reason": str(error),
                                }
                            outcomes.append(outcome)
                            if outcome.get("status") == "submitted":
                                submitted_count += 1
                        print(json.dumps({
                            "cycle": cycle,
                            "status": "processed" if outcomes else "no_eligible_tasks",
                            "outcomes": outcomes,
                        }, indent=2, default=str), flush=True)
                        if args.continuous and any(
                            outcome.get("status") == "submitted"
                            for outcome in outcomes
                        ):
                            logger.info(
                                "Task submitted; immediately searching for new tasks"
                            )
                            continue
                    except Exception:
                        logger.exception("Auto-work cycle %s failed", cycle)
                    if not args.continuous:
                        break
                    logger.info(
                        "Next discovery cycle in %s seconds; press Ctrl+C to stop",
                        args.poll_interval,
                    )
                    await asyncio.sleep(args.poll_interval)
            except (KeyboardInterrupt, asyncio.CancelledError):
                logger.info("Continuous auto-work stopped by user")
            return

        if args.approve_task:
            platform, task_id = args.approve_task
            platform = canonical_platform(platform)
            database = TaskDatabase()
            if database.get_task(platform, task_id) is None:
                if platform == "Taskmarket":
                    try:
                        task = await TaskmarketAdapter().get_task(task_id)
                    except httpx.HTTPStatusError as exc:
                        if exc.response.status_code != 404:
                            raise
                        task = None
                    if task is not None:
                        database.save_task(task)
                if database.get_task(platform, task_id) is None:
                    parser.error(
                        f"Taskmarket task not found: {task_id}. "
                        "Check the task ID and confirm it is still available."
                    )
            database.update_status(platform, task_id, "approved")
            print(
                f"Approved {platform}/{task_id} for local agent execution. "
                "This does not accept the task on the marketplace."
            )
            return

        if args.execute_task:
            platform, task_id = args.execute_task
            platform = canonical_platform(platform)
            registry = build_tool_registry()
            agent = ToolAgent(LocalLLM(), registry)
            runner = PersistentTaskRunner(agent, TaskDatabase())
            result = await runner.run(platform, task_id)
            print(json.dumps({
                "success": result.success,
                "answer": result.answer,
                "error": result.error,
                "verification": result.verification,
            }, indent=2, default=str))
            return

        if args.task_history:
            platform, task_id = args.task_history
            platform = canonical_platform(platform)
            history = TaskDatabase().list_executions(platform, task_id)
            print(json.dumps(history, indent=2, default=str))
            return

        await DeveloperOrchestrator().run(args.limit)

    except httpx.HTTPError:
        logger.exception("Marketplace API request failed")


if __name__ == "__main__":
    asyncio.run(main())

