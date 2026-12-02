
import unittest

from agent.work_item import WorkItem
from agent.planner.classifier import TaskClassifier
from agent.planner.task_planner import TaskPlanner


class TestTaskPlanner(unittest.TestCase):

    def setUp(self):
        self.classifier = TaskClassifier()
        self.planner = TaskPlanner()

    def create_work_item(self, title, description):
        return WorkItem(
            work_id="test:001",
            source="test",
            source_id="001",
            title=title,
            description=description,
        )

    def test_data_analysis_plan(self):
        work = self.create_work_item(
            "Analyze sales data",
            "Analyze a CSV dataset and create visualizations.",
        )

        classification = self.classifier.classify(work)
        plan = self.planner.create_plan(work, classification)

        self.assertEqual(plan.category, "data_analysis")
        self.assertGreater(len(plan.steps), 0)
        self.assertEqual(plan.steps[0].tool, "python")

    def test_programming_plan(self):
        work = self.create_work_item(
            "Build Python software",
            "Write a Python program to automate file processing.",
        )

        classification = self.classifier.classify(work)
        plan = self.planner.create_plan(work, classification)

        self.assertEqual(plan.category, "programming")
        self.assertIn("code_executor", [s.tool for s in plan.steps])
        self.assertIn("test_runner", [s.tool for s in plan.steps])

    def test_plan_serialization(self):
        work = self.create_work_item(
            "Research competitors",
            "Investigate competitors and gather information.",
        )

        classification = self.classifier.classify(work)
        plan = self.planner.create_plan(work, classification)

        result = plan.to_dict()

        self.assertEqual(result["work_id"], "test:001")
        self.assertIsInstance(result["steps"], list)
        self.assertEqual(result["steps"][0]["step_id"], 1)

    def test_unclassified_task_rejected(self):
        work = self.create_work_item(
            "Complete assignment",
            "Please handle this assignment.",
        )

        classification = self.classifier.classify(work)

        with self.assertRaises(ValueError):
            self.planner.create_plan(work, classification)


if __name__ == "__main__":
    unittest.main()

