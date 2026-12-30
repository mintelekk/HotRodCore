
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
                "Web search and source retrieval (free DuckDuckGo search; no key required)",
                "Original image generation and reference-image editing (OpenAI API key and paid API opt-in required)",
                "Platform-formatted content drafts",
                "DEV.to, X, and Bluesky publishing (account credentials and publication opt-in required)",
            ],

            integrations=[
                "Taskmarket discovery API and official CLI for worker actions",
                "Ollama API",
                "DuckDuckGo search (no API key; may be throttled)",
                "OpenAI Images API (conditional on configuration)",
                "Forem/DEV.to, X API, and Bluesky AT Protocol (conditional on configuration)",
            ],

            limitations=[
                "Automatic Taskmarket execution supports Bounty and unstaked Claim tasks",
                "Worker identity gates support ERC-8004 registration, Taskmarket reputation checks, and TAP verification checks; reputation requires five accepted jobs and TAP enrolment requires owner verification",
                "Automatic execution supports verified payout-neutral Task Hook V2 hooks; it skips unknown or payout-changing hooks, paid actions, and evaluators",
                "Marketplace deliverables are limited to verified text answers",
                "Medium publications are generated as local drafts; its API does not support new integrations and prohibits automated generated posts",
                "Paid web and image calls require HOTRODCORE_ALLOW_PAID_APIS=1",
                "Public publishing requires HOTRODCORE_ALLOW_PUBLICATION=1 and is off by default",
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

