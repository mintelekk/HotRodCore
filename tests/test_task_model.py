import unittest
from decimal import Decimal

from marketplaces.models import Task


class TestTaskModel(unittest.TestCase):

    def test_create_task(self):
        task = Task(
            platform="Taskmarket",
            task_id="123",
            title="Fix Python API bug",
            description="Fix an authentication bug in a FastAPI application.",
            reward=25.50,
            currency="USD",
            languages=["Python", "JavaScript"]
        )

        self.assertEqual(task.platform, "Taskmarket")
        self.assertEqual(task.reward, Decimal("25.5"))
        self.assertEqual(task.languages, ["python", "javascript"])

    def test_empty_title_rejected(self):
        with self.assertRaises(ValueError):
            Task(
                platform="Taskmarket",
                task_id="123",
                title="",
                description="Example description"
            )

    def test_negative_reward_rejected(self):
        with self.assertRaises(ValueError):
            Task(
                platform="Taskmarket",
                task_id="123",
                title="Example task",
                description="Example description",
                reward=-10
            )


if __name__ == "__main__":
    unittest.main()
