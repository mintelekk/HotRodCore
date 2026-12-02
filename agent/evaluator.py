
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from marketplaces.models import Task


@dataclass
class Evaluation:
    task_id: str
    score: int
    eligible: bool
    matched_skills: list[str]
    specialized_requirements: list[str]
    reasons: list[str]


class TaskEvaluator:
    """
    Evaluates operational readiness, not human programming skills.

    Technical feasibility is assessed separately by Qwen.
    """

    def __init__(self, min_reward=Decimal("5")):
        self.min_reward = Decimal(str(min_reward))

    def evaluate(self, task: Task) -> Evaluation:

        score = 100
        reasons = []
        blockers = []

        # 1. Validate task description.
        description = (task.description or "").strip()

        if len(description) < 20:
            score -= 25
            blockers.append("Task description is insufficient")
        else:
            reasons.append("Task description is available")

        # 2. Validate reward.
        if task.reward is None:
            score -= 30
            blockers.append("Task reward is missing")

        elif task.reward < self.min_reward:
            score -= 30
            blockers.append("Task reward is below minimum")

        else:
            reasons.append("Task reward meets minimum")

        # 3. Check deadline.
        expired = False

        if task.deadline is None:
            score -= 10
            reasons.append("Deadline not provided")

        else:
            deadline = task.deadline

            if deadline.tzinfo is None:
                deadline = deadline.replace(
                    tzinfo=timezone.utc
                )

            if deadline <= datetime.now(timezone.utc):
                expired = True
                score -= 50
                blockers.append("Deadline has passed")
            else:
                reasons.append("Task deadline is valid")

        # 4. Validate task identity.
        if not task.platform or not task.task_id:
            blockers.append("Task identity is incomplete")
            score -= 30
        else:
            reasons.append("Task identity is available")

        # Operational eligibility is independent of technical fit.
        eligible = (
            not blockers
            and not expired
        )

        if blockers:
            reasons.extend(blockers)

        return Evaluation(
            task_id=task.task_id,
            score=max(0, min(score, 100)),
            eligible=eligible,

            # These fields remain for database compatibility.
            # Technical skills are evaluated by Qwen.
            matched_skills=[],
            specialized_requirements=[],

            reasons=reasons,
        )

