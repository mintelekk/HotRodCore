
from dataclasses import dataclass, asdict


@dataclass
class AgentCapabilities:
    model: str
    runtime: str
    programming_languages: list[str]
    development_tools: list[str]
    execution_tools: list[str]
    integrations: list[str]
    limitations: list[str]

    def to_dict(self):
        return asdict(self)

    def to_prompt(self):
        import json

        return json.dumps(
            self.to_dict(),
            indent=2
        )


class CapabilityRegistry:

    def __init__(self):

        self.capabilities = AgentCapabilities(

            model="Qwen3.5 4B",

            runtime="Ollama local inference",

            programming_languages=[
                "Python",
                "JavaScript",
                "TypeScript",
                "Java",
                "C",
                "C++",
                "C#",
                "Ruby",
                "SQL",
                "HTML",
                "CSS",
                "Go",
                "Rust",
            ],

            development_tools=[
                "Python 3.12",
                "Node.js 26",
                "npm",
                "Git",
                "OpenClaw",
                "Ollama",
            ],

            execution_tools=[
                "Python execution",
                "HTTP requests",
                "SQLite",
            ],

            integrations=[
                "Taskmarket discovery API and official CLI for worker actions",
                "Ollama API",
            ],

            limitations=[
                "Automatic Taskmarket execution supports Bounty and unstaked Claim tasks",
                "Automatic execution skips paid actions, task hooks, and evaluators",
                "Marketplace deliverables are limited to verified text answers",
                "OpenClaw coding-agent workflow is not implemented",
                "No automated code testing pipeline yet",
                "No automatic payout withdrawal; transfers use explicit wallet commands",
                "Complex tasks may exceed local model capabilities",
            ],
        )

    def get_capabilities(self):
        return self.capabilities

    def get_profile(self):
        return self.capabilities.to_dict()

    def get_prompt(self):
        return self.capabilities.to_prompt()

