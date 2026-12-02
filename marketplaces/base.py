from abc import ABC, abstractmethod

from marketplaces.models import Task


class MarketplaceAdapter(ABC):
    """Base interface for all marketplace integrations."""

    @property
    @abstractmethod
    def platform(self) -> str:
        """Return the marketplace name."""
        pass

    @abstractmethod
    async def fetch_tasks(self) -> list[Task]:
        """Retrieve available tasks from the marketplace."""
        pass

    @abstractmethod
    async def get_task(self, task_id: str) -> Task | None:
        """Retrieve a specific task by its ID."""
        pass
