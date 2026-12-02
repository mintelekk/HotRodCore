
from types import SimpleNamespace

from database.database import TaskDatabase
from marketplaces.models import Task


def test_save_and_retrieve_hybrid_ranking(tmp_path):

    # Create a temporary database for this test.
    db = TaskDatabase(tmp_path / "hybrid_test.db")

    # Create a sample marketplace task.
    task = Task(
        platform="taskmarket",
        task_id="hybrid-001",
        title="Build a Python API",
        description="Build a REST API using Python and FastAPI.",
        reward=50,
        currency="OUSD",
        languages=["python"],
    )

    db.save_task(task)

    # Simulate the existing Python evaluator.
    python_evaluation = SimpleNamespace(
        task_id="hybrid-001",
        score=62,
        eligible=True,
        matched_skills=["python", "fastapi"],
        specialized_requirements=[],
        reasons=[],
    )

    db.record_evaluation("taskmarket", python_evaluation)

    # Simulate the hybrid ranker output.
    ranking = SimpleNamespace(
        task_id="hybrid-001",
        python_score=62,
        llm_score=92,
        combined_score=80,
        technical_fit=True,
        recommended=True,
        requires_review=False,
        missing_skills=[],
        reasons=[],
    )

    db.record_hybrid_ranking("taskmarket", ranking)

    # Retrieve the saved task.
    saved_task = db.get_task("taskmarket", "hybrid-001")

    assert saved_task is not None
    assert saved_task["python_score"] == 62
    assert saved_task["llm_score"] == 92
    assert saved_task["combined_score"] == 80
    assert saved_task["technical_fit"] is True
    assert saved_task["recommended"] is True
    assert saved_task["requires_review"] is False
    assert saved_task["missing_skills"] == []

    # Verify recommended-task filtering.
    recommended = db.list_tasks(recommended_only=True)

    assert len(recommended) == 1
    assert recommended[0]["task_id"] == "hybrid-001"

    print("\nHybrid ranking successfully saved and retrieved!")
    print(f"Python score: {saved_task['python_score']}")
    print(f"Qwen score: {saved_task['llm_score']}")
    print(f"Combined score: {saved_task['combined_score']}")


def test_hybrid_ranking_requires_existing_task(tmp_path):

    db = TaskDatabase(tmp_path / "empty_test.db")

    ranking = SimpleNamespace(
        task_id="missing-001",
        python_score=50,
        llm_score=80,
        combined_score=68,
        technical_fit=True,
        recommended=False,
        requires_review=True,
        missing_skills=[],
        reasons=["Manual review required"],
    )

    try:
        db.record_hybrid_ranking("taskmarket", ranking)
        assert False, "Expected ValueError"
    except ValueError:
        pass

