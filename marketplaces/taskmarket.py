from datetime import datetime
from decimal import Decimal

import httpx

from marketplaces.base import MarketplaceAdapter
from marketplaces.models import Task


class TaskmarketAdapter(MarketplaceAdapter):
    """Read-only integration with the Taskmarket API."""

    BASE_URL = "https://api.taskmarket.dev"

    def __init__(self, limit: int = 20, chain_id: int | None = None):
        self.limit = limit
        self.chain_id = chain_id

    @property
    def platform(self) -> str:
        return "Taskmarket"

    def normalize_task(self, raw: dict) -> Task:
        """Convert a Taskmarket response into our Task model."""

        description = raw["description"]
        task_id = raw["id"]

        # Taskmarket rewards are represented in six-decimal base units.
        reward = Decimal(str(raw["reward"])) / Decimal("1000000")

        chain_id = str(raw.get("chainId", ""))

        currencies = {
            "8453": "USDC",
            "84532": "USDC",
            "4217": "OUSD",
            "42431": "OUSD",
        }

        currency = currencies.get(chain_id)

        deadline = raw.get("expiryTime")

        if deadline:
            deadline = datetime.fromisoformat(
                deadline.replace("Z", "+00:00")
            )

        title = description.splitlines()[0][:120]

        return Task(
            platform=self.platform,
            task_id=task_id,
            title=title,
            description=description,
            reward=reward,
            currency=currency,
            deadline=deadline,
            requirements=raw.get("tags", []),
            task_url=f"https://taskmarket.dev/tasks/{task_id}",
        )

    async def fetch_tasks(self) -> list[Task]:
        """Fetch open tasks from Taskmarket."""

        params = {
            "status": "open",
            "limit": self.limit,
            "sort": "reward_desc",
        }
        if self.chain_id is not None:
            params["chainId"] = self.chain_id

        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                f"{self.BASE_URL}/api/tasks",
                params=params,
            )

            response.raise_for_status()
            payload = response.json()

        return [
            self.normalize_task(task)
            for task in payload.get("tasks", [])
        ]

    async def get_task(self, task_id: str) -> Task | None:
        """Retrieve one task by ID."""

        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(
                f"{self.BASE_URL}/api/tasks/{task_id}"
            )

            response.raise_for_status()
            raw = response.json()

        if raw is None:
            return None

        return self.normalize_task(raw)
