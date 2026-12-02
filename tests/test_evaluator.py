
import unittest

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from marketplaces.models import Task
from agent.evaluator import TaskEvaluator


class TestTaskEvaluator(unittest.TestCase):

    def setUp(self):
        self.evaluator = TaskEvaluator()

    def make_task(
        self,
        title="Build software",
        description="Develop and deliver a software application.",
        reward=50,
        deadline=None,
    ):
        return Task(
            platform="Taskmarket",
            task_id="001",
            title=title,
            description=description,
            reward=(
                Decimal(str(reward))
                if reward is not None
                else None
            ),
            deadline=deadline,
        )

    def test_valid_task_is_operationally_eligible(self):
        task = self.make_task(
            deadline=datetime.now(timezone.utc)
            + timedelta(days=10),
        )

        result = self.evaluator.evaluate(task)

        self.assertTrue(result.eligible)
        self.assertEqual(result.score, 100)

    def test_no_matching_programming_skills_required(self):
        task = self.make_task(
            title="Create artwork",
            description="Build a 3D city model.",
        )

        result = self.evaluator.evaluate(task)

        # Technical fit is evaluated separately by Qwen.
        self.assertTrue(result.eligible)
        self.assertEqual(result.matched_skills, [])
        self.assertEqual(
            result.specialized_requirements,
            [],
        )

    def test_expired_task_is_ineligible(self):
        task = self.make_task(
            deadline=datetime.now(timezone.utc)
            - timedelta(days=1),
        )

        result = self.evaluator.evaluate(task)

        self.assertFalse(result.eligible)
        self.assertIn(
            "Deadline has passed",
            result.reasons,
        )

    def test_missing_reward_is_ineligible(self):
        task = self.make_task(reward=None)

        result = self.evaluator.evaluate(task)

        self.assertFalse(result.eligible)

    def test_reward_below_minimum_is_ineligible(self):
        task = self.make_task(reward=2)

        result = self.evaluator.evaluate(task)

        self.assertFalse(result.eligible)

    def test_missing_deadline_requires_no_automatic_rejection(self):
        task = self.make_task(deadline=None)

        result = self.evaluator.evaluate(task)

        self.assertTrue(result.eligible)
        self.assertIn(
            "Deadline not provided",
            result.reasons,
        )

    def test_short_description_is_ineligible(self):
        task = self.make_task(
            description="Build something."
        )

        result = self.evaluator.evaluate(task)

        self.assertFalse(result.eligible)

    def test_specialized_task_can_be_operationally_eligible(self):
        task = self.make_task(
            title="Build a Python 3D game",
            description="Create a multiplayer game with a 3D environment.",
        )

        result = self.evaluator.evaluate(task)

        # Qwen determines whether the agent can build it.
        self.assertTrue(result.eligible)


if __name__ == "__main__":
    unittest.main()

