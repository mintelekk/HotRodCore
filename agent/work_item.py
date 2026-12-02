
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal


@dataclass
class WorkItem:
    """
    Standard representation of any work assigned to the AI agent.
    """

    work_id: str
    source: str
    source_id: str

    title: str
    description: str

    category: str = "unclassified"

    requirements: list[str] = field(default_factory=list)
    inputs: list[str] = field(default_factory=list)
    deliverables: list[str] = field(default_factory=list)

    budget: Decimal | None = None
    currency: str | None = None

    deadline: datetime | None = None
    customer_id: str | None = None

    status: str = "discovered"

    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        self.work_id = self.work_id.strip()
        self.source = self.source.strip()
        self.source_id = self.source_id.strip()
        self.title = self.title.strip()
        self.description = self.description.strip()

        if not all([
            self.work_id,
            self.source,
            self.source_id,
            self.title,
            self.description,
        ]):
            raise ValueError(
                "Work item identity and description are required"
            )

        if self.budget is not None:
            self.budget = Decimal(str(self.budget))

            if self.budget < 0:
                raise ValueError("Budget cannot be negative")

    @classmethod
    def from_marketplace_task(cls, task):
        """
        Convert an existing marketplace Task into a WorkItem.
        """

        return cls(
            work_id=f"{task.platform}:{task.task_id}",
            source=task.platform,
            source_id=task.task_id,
            title=task.title,
            description=task.description,
            requirements=list(task.requirements or []),
            budget=task.reward,
            currency=task.currency,
            deadline=task.deadline,
            metadata={
                "task_url": task.task_url,
                "languages": list(task.languages or []),
            },
        )

