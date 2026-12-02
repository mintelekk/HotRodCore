import asyncio

from marketplaces.taskmarket import TaskmarketAdapter


async def main():
    adapter = TaskmarketAdapter(limit=10)

    tasks = await adapter.fetch_tasks()

    print(f"\nFound {len(tasks)} tasks\n")

    for task in tasks:
        print("-" * 50)
        print(f"ID: {task.task_id}")
        print(f"Title: {task.title}")
        print(f"Reward: {task.reward} {task.currency or 'unknown currency'}")
        print(f"Tags: {task.requirements}")
        print(f"Deadline: {task.deadline}")
        print(f"URL: {task.task_url}")


if __name__ == "__main__":
    asyncio.run(main())
