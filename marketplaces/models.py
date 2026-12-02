from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Optional


@dataclass
class Task:
    """Normalized representation of a software development task."""

    platform: str
    task_id: str
    title: str
    description: str

    reward: Optional[Decimal] = None
    currency: Optional[str] = None
    deadline: Optional[datetime] = None
    languages: list[str] = field(default_factory=list)
    requirements: list[str] = field(default_factory=list)
    task_url: Optional[str] = None

    def __post_init__(self):
        # Validate required fields
        if not self.platform.strip():
            raise ValueError("Platform cannot be empty")

        if not self.task_id.strip():
            raise ValueError("Task ID cannot be empty")

        if not self.title.strip():
            raise ValueError("Task title cannot be empty")

        if not self.description.strip():
            raise ValueError("Task description cannot be empty")

        # Normalize reward
        if self.reward is not None:
            self.reward = Decimal(str(self.reward))

            if self.reward < 0:
                raise ValueError("Reward cannot be negative")

        # Normalize language names
        self.languages = [
            language.strip().lower()
            for language in self.languages
            if language.strip()
        ]
