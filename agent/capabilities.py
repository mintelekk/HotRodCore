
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
                "Taskmarket read-only API",
                "Ollama API",
            ],

            limitations=[
                "Docker is installed but task execution is not integrated",
                "OpenClaw coding-agent workflow is not implemented",
                "No automated code testing pipeline yet",
                "No autonomous task submission",
                "No payment or transaction integration",
                "Complex tasks may exceed local model capabilities",
            ],
        )

    def get_capabilities(self):
        return self.capabilities

    def get_profile(self):
        return self.capabilities.to_dict()

    def get_prompt(self):
        return self.capabilities.to_prompt()

