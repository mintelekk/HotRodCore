
from enum import Enum


class TaskStatus(str, Enum):
    DISCOVERED = "discovered"
    EVALUATED = "evaluated"
    APPROVED = "approved"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    COMPLETED = "completed"
    REJECTED = "rejected"
    FAILED = "failed"

