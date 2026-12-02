import asyncio
import unittest

from marketplaces.base import MarketplaceAdapter
from marketplaces.models import Task


class FakeMarketplace(MarketplaceAdapter):

    @property
    def platform(self) -> str:
        return "FakeMarket"

    async def fetch_tasks(self) -> list[Task]:
        return [
            Task(
                platform=self.platform,
                task_id="001",
                title="Fix Python bug",
                description="Fix a bug in a Python application.",
                languages=["Python"]
            )
        ]

    async def get_task(self, task_id: str) -> Task | None:
        tasks = await self.fetch_tasks()

        for task in tasks:
            if task.task_id == task_id:
                return task

        return None


class TestMarketplaceAdapter(unittest.TestCase):

    def test_fetch_tasks(self):
        adapter = FakeMarketplace()
        tasks = asyncio.run(adapter.fetch_tasks())

        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].task_id, "001")

    def test_get_task(self):
        adapter = FakeMarketplace()
        task = asyncio.run(adapter.get_task("001"))

        self.assertIsNotNone(task)
        self.assertEqual(task.title, "Fix Python bug")

    def test_missing_task(self):
        adapter = FakeMarketplace()
        task = asyncio.run(adapter.get_task("999"))

        self.assertIsNone(task)


if __name__ == "__main__":
    unittest.main()
