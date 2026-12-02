import asyncio

from marketplaces.taskmarket import TaskmarketAdapter
from agent.evaluator import TaskEvaluator


async def main():
    adapter = TaskmarketAdapter(limit=10)
    evaluator = TaskEvaluator()

    tasks = await adapter.fetch_tasks()

    results = [
        (task, evaluator.evaluate(task))
        for task in tasks
    ]

    results.sort(
        key=lambda item: item[1].score,
        reverse=True,
    )

    print("\nTASK EVALUATION RESULTS")
    print("=" * 60)

    for task, result in results:
        status = "ELIGIBLE" if result.eligible else "SKIPPED"

        print(f"\n{status} | Score: {result.score}/100")
        print(f"Title: {task.title}")
        print(f"Reward: {task.reward} {task.currency}")
        print(f"Matched skills: {result.matched_skills}")

        for reason in result.reasons:
            print(f"  - {reason}")


if __name__ == "__main__":
    asyncio.run(main())
