
import asyncio

from marketplaces.taskmarket import TaskmarketAdapter
from agent.llm_client import LLMClient
from agent.evaluator import TaskEvaluator


async def main():
    marketplace = TaskmarketAdapter(limit=20)
    client = LLMClient(timeout=300)
    evaluator = TaskEvaluator()

    tasks = await marketplace.fetch_tasks()

    if not tasks:
        print("No marketplace tasks found.")
        return

    # Find two contrasting task types.
    visualizer = None
    specialized = None

    for task in tasks:
        text = f"{task.title} {task.description}".lower()

        if visualizer is None and any(
            word in text
            for word in ["visualizer", "dashboard", "analytics"]
        ):
            visualizer = task

        if specialized is None and any(
            word in text
            for word in ["3d", "blender", "three.js"]
        ):
            specialized = task

    skills = sorted(
        evaluator.DIRECT_SKILLS
        | evaluator.ADJACENT_SKILLS
    )

    comparisons = [
        ("Dashboard / API task", visualizer),
        ("Specialized 3D task", specialized),
    ]

    for category, task in comparisons:
        print(f"\n{'=' * 55}")
        print(category)

        if task is None:
            print("No matching task found.")
            continue

        print(f"Title: {task.title}")
        print(f"Reward: {task.reward} {task.currency}")
        print("Sending to Qwen...\n")

        try:
            result = await client.assess_task(task, skills)

            print(f"Technical fit: {result['technical_fit']}")
            print(f"Score: {result['fit_score']}/100")
            print(f"Complexity: {result['complexity']}")
            print(f"Estimated hours: {result['estimated_hours']}")
            print(f"Matched skills: {result['matched_skills']}")
            print(f"Missing skills: {result['missing_skills']}")
            print(f"Risks: {result['risks']}")
            print(f"Reasoning: {result['reasoning']}")

        except Exception as exc:
            print(f"Assessment failed: {exc}")


if __name__ == "__main__":
    asyncio.run(main())

