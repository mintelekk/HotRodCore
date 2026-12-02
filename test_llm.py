
import asyncio

from marketplaces.taskmarket import TaskmarketAdapter
from agent.llm_client import LLMClient
from agent.evaluator import TaskEvaluator


async def main():
    marketplace = TaskmarketAdapter(limit=1)
    client = LLMClient()

    # Fetch one real marketplace task
    tasks = await marketplace.fetch_tasks()

    if not tasks:
        print("No marketplace tasks found.")
        return

    task = tasks[0]

    print(f"\nTask: {task.title}")
    print(f"Reward: {task.reward} {task.currency}")
    print("\nSending task to Qwen...\n")

    # Use the skills already defined in our evaluator
    evaluator = TaskEvaluator()
    skills = (
        evaluator.DIRECT_SKILLS
        | evaluator.ADJACENT_SKILLS
    )

    result = await client.assess_task(
        task,
        sorted(skills)
    )

    print("QWEN ASSESSMENT")
    print("=" * 40)

    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    asyncio.run(main())

