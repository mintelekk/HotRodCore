import unittest
from decimal import Decimal
from datetime import datetime, timezone

from marketplaces.taskmarket import TaskmarketAdapter


class TestTaskmarketAdapter(unittest.TestCase):

    def setUp(self):
        self.adapter = TaskmarketAdapter()

    def test_normalize_task(self):
        raw = {
            "id": "task-123",
            "description": "Fix Python authentication bug\nAdditional details",
            "reward": "25000000",
            "expiryTime": "2026-12-10T12:00:00Z",
            "tags": ["python", "backend"],
            "chainId": 8453,
        }

        task = self.adapter.normalize_task(raw)

        self.assertEqual(task.platform, "Taskmarket")
        self.assertEqual(task.task_id, "task-123")
        self.assertEqual(task.title, "Fix Python authentication bug")
        self.assertEqual(task.reward, Decimal("25"))
        self.assertEqual(task.currency, "USDC")
        self.assertEqual(task.languages, [])
        self.assertEqual(
            task.requirements,
            ["python", "backend"]
        )
        self.assertEqual(
            task.deadline,
            datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
        )


if __name__ == "__main__":
    unittest.main()
