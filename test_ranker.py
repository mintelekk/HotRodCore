
from agent.ranker import OpportunityRanker
from agent.evaluator import TaskEvaluator
from marketplaces.models import Task


def main():

    task = Task(
        platform="taskmarket",
        task_id="test-001",
        title="Build a Python API",
        description="Build a REST API using Python and FastAPI.",
        reward=50,
        currency="OUSD",
        languages=["python"],
    )

    evaluator = TaskEvaluator()
    python_result = evaluator.evaluate(task)

    # Simulated Qwen assessment for an isolated ranker test.
    llm_result = {
        "technical_fit": True,
        "fit_score": 92,
        "matched_skills": ["python", "fastapi"],
        "missing_skills": [],
        "complexity": "medium",
        "estimated_hours": 10,
        "risks": [],
        "reasoning": "Strong match for Python API development.",
    }

    ranker = OpportunityRanker()

    result = ranker.rank(python_result, llm_result)

    print("\nHYBRID OPPORTUNITY RANKING")
    print("=" * 40)

    for field, value in vars(result).items():
        print(f"{field}: {value}")


if __name__ == "__main__":
    main()

