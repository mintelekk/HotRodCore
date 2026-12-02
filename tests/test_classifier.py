
import unittest

from agent.work_item import WorkItem
from agent.planner.classifier import TaskClassifier


class TestTaskClassifier(unittest.TestCase):

    def setUp(self):
        self.classifier = TaskClassifier()

    def create_work_item(self, title, description):
        return WorkItem(
            work_id="test:001",
            source="test",
            source_id="001",
            title=title,
            description=description,
        )

    def test_data_analysis(self):
        work = self.create_work_item(
            "Analyze sales data",
            "Analyze a CSV dataset and create visualizations.",
        )

        result = self.classifier.classify(work)

        self.assertEqual(result.category, "data_analysis")

    def test_programming(self):
        work = self.create_work_item(
            "Build a Python script",
            "Write a Python program to automate file processing.",
        )

        result = self.classifier.classify(work)

        self.assertEqual(result.category, "programming")

    def test_research(self):
        work = self.create_work_item(
            "Research competitors",
            "Investigate competitors and gather information.",
        )

        result = self.classifier.classify(work)

        self.assertEqual(result.category, "research")

    def test_unclassified(self):
        work = self.create_work_item(
            "Complete this task",
            "Please handle this assignment.",
        )

        result = self.classifier.classify(work)

        self.assertEqual(result.category, "unclassified")
        self.assertTrue(result.requires_review)


if __name__ == "__main__":
    unittest.main()

