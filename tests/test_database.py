
import unittest
import tempfile

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from database.database import TaskDatabase
from database.models import TaskStatus
from marketplaces.models import Task
from agent.evaluator import Evaluation


class TestTaskDatabase(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        self.db = TaskDatabase(
            f"{self.temp_dir.name}/test.db"
        )

        self.task = Task(
            platform="Taskmarket",
            task_id="123",
            title="Build Python API",
            description="Create a FastAPI backend.",
            reward=Decimal("25.50"),
            currency="OUSD",
            deadline=datetime.now(timezone.utc)
            + timedelta(days=5),
            languages=["Python"],
            requirements=["backend"],
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_save_and_retrieve_task(self):
        self.db.save_task(self.task)

        result = self.db.get_task("Taskmarket", "123")

        self.assertIsNotNone(result)
        self.assertEqual(result["title"], "Build Python API")
        self.assertEqual(result["reward"], "25.50")
        self.assertEqual(result["languages"], ["python"])
        self.assertEqual(result["status"], "discovered")

    def test_duplicate_task_does_not_create_duplicate(self):
        self.db.save_task(self.task)
        self.db.save_task(self.task)

        results = self.db.list_tasks()

        self.assertEqual(len(results), 1)

    def test_resaving_preserves_status(self):
        self.db.save_task(self.task)

        self.db.update_status(
            "Taskmarket", "123", TaskStatus.APPROVED
        )

        self.db.save_task(self.task)

        result = self.db.get_task("Taskmarket", "123")

        self.assertEqual(result["status"], "approved")

    def test_record_evaluation(self):
        self.db.save_task(self.task)

        evaluation = Evaluation(
            task_id="123",
            score=85,
            eligible=True,
            matched_skills=["python", "fastapi"],
            specialized_requirements=[],
            reasons=["Good technical match"],
        )

        self.db.record_evaluation("Taskmarket", evaluation)

        result = self.db.get_task("Taskmarket", "123")

        self.assertEqual(result["score"], 85)
        self.assertTrue(result["eligible"])
        self.assertEqual(result["status"], "evaluated")
        self.assertIn("python", result["matched_skills"])

    def test_update_status(self):
        self.db.save_task(self.task)

        updated = self.db.update_status(
            "Taskmarket", "123", "approved"
        )

        self.assertTrue(updated)

        result = self.db.get_task("Taskmarket", "123")

        self.assertEqual(result["status"], "approved")

    def test_invalid_status(self):
        self.db.save_task(self.task)

        with self.assertRaises(ValueError):
            self.db.update_status(
                "Taskmarket", "123", "invalid_status"
            )

    def test_list_eligible_tasks(self):
        self.db.save_task(self.task)

        evaluation = Evaluation(
            task_id="123",
            score=85,
            eligible=True,
            matched_skills=["python"],
            specialized_requirements=[],
            reasons=["Good match"],
        )

        self.db.record_evaluation("Taskmarket", evaluation)

        results = self.db.list_tasks(eligible_only=True)

        self.assertEqual(len(results), 1)
        self.assertTrue(results[0]["eligible"])


if __name__ == "__main__":
    unittest.main()

