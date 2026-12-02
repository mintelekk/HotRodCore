	
from dataclasses import dataclass, field


@dataclass
class PlanStep:
    step_id: int
    description: str
    tool: str
    expected_output: str
    verification: str


@dataclass
class ExecutionPlan:
    work_id: str
    category: str
    steps: list[PlanStep] = field(default_factory=list)
    requires_human_review: bool = False

    def to_dict(self):
        return {
            "work_id": self.work_id,
            "category": self.category,
            "requires_human_review": self.requires_human_review,
            "steps": [
                {
                    "step_id": step.step_id,
                    "description": step.description,
                    "tool": step.tool,
                    "expected_output": step.expected_output,
                    "verification": step.verification,
                }
                for step in self.steps
            ],
        }


class TaskPlanner:
    """
    Converts classified work into structured execution plans.
    """

    def create_plan(self, work_item, classification):
        category = classification.category

        if category == "unclassified":
            raise ValueError(
                "Cannot create a plan for an unclassified task."
            )

        plan = self._generate_plan(work_item, category)

        return ExecutionPlan(
            work_id=work_item.work_id,
            category=category,
            steps=plan,
            requires_human_review=classification.requires_review,
        )

    def _generate_plan(self, work_item, category):
        """
        Generate an initial workflow based on task category.
        """

        workflows = {
            "research": [
                ("Identify research questions", "llm"),
                ("Gather information from reliable sources", "web_search"),
                ("Compare and analyze findings", "llm"),
                ("Produce a research report", "document_writer"),
                ("Verify sources and conclusions", "quality_control"),
            ],

            "data_analysis": [
                ("Inspect the input dataset", "python"),
                ("Load and clean the data", "python"),
                ("Perform statistical analysis", "python"),
                ("Generate visualizations", "python"),
                ("Produce an analysis report", "document_writer"),
                ("Verify calculations and outputs", "quality_control"),
            ],

            "document_processing": [
                ("Inspect the source document", "file_reader"),
                ("Extract document contents", "document_parser"),
                ("Process or summarize the contents", "llm"),
                ("Generate the requested output", "document_writer"),
                ("Verify the output", "quality_control"),
            ],

            "writing": [
                ("Analyze the writing requirements", "llm"),
                ("Create an initial draft", "llm"),
                ("Review and improve the draft", "llm"),
                ("Verify requirements and formatting", "quality_control"),
            ],

            "programming": [
                ("Analyze software requirements", "llm"),
                ("Design the implementation", "llm"),
                ("Write the code", "code_executor"),
                ("Run automated tests", "test_runner"),
                ("Review and verify the implementation", "quality_control"),
            ],

            "web_automation": [
                ("Analyze the requested browser workflow", "llm"),
                ("Navigate to the required website", "browser"),
                ("Perform the requested actions", "browser"),
                ("Verify the resulting state", "quality_control"),
            ],

            "api_integration": [
                ("Analyze API requirements", "llm"),
                ("Inspect API documentation", "http_client"),
                ("Implement the integration", "code_executor"),
                ("Test API requests and responses", "test_runner"),
                ("Verify integration behavior", "quality_control"),
            ],
        }

        if category not in workflows:
            raise ValueError(f"Unsupported category: {category}")

        return [
            PlanStep(
                step_id=index,
                description=description,
                tool=tool,
                expected_output=f"Completed: {description}",
                verification=f"Verify that: {description.lower()}",
            )
            for index, (description, tool)
            in enumerate(workflows[category], start=1)
        ]

