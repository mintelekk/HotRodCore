from agent.capabilities import CapabilityRegistry
import argparse
import asyncio
import logging

import httpx

from marketplaces.taskmarket import TaskmarketAdapter
from agent.evaluator import TaskEvaluator
from agent.llm_client import LLMClient
from agent.ranker import OpportunityRanker
from database.database import TaskDatabase


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s",
)

logger = logging.getLogger(__name__)


class DeveloperOrchestrator:
    """Coordinates marketplace discovery, evaluation, and ranking."""

    def __init__(self):
        self.marketplace = TaskmarketAdapter()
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

    async def run(self, limit=5):
        """Execute the complete discovery and evaluation workflow."""

        tasks = await self.discover_tasks(limit)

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
            "No tasks have been automatically accepted, "
            "bid on, or submitted."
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

    args = parser.parse_args()

    if args.limit < 1:
        parser.error("--limit must be at least 1")

    orchestrator = DeveloperOrchestrator()

    try:
        await orchestrator.run(args.limit)

    except httpx.HTTPError:
        logger.exception("Marketplace API request failed")


if __name__ == "__main__":
    asyncio.run(main())

