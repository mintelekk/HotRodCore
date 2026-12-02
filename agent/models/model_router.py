
from dataclasses import dataclass


@dataclass
class ModelConfig:
    provider: str
    model: str
    base_url: str | None = None


@dataclass
class ModelRoute:
    model: ModelConfig
    complexity: str
    requires_human_review: bool = False
    reason: str = ""


class ModelUnavailableError(Exception):
    """Raised when no suitable model is configured."""


class ModelRouter:
    """
    Selects an LLM based on task complexity.
    """

    def __init__(
        self,
        local_model: ModelConfig | None = None,
        cloud_model: ModelConfig | None = None,
    ):
        self.local_model = local_model or ModelConfig(
            provider="ollama",
            model="qwen3.5:4b",
            base_url="http://localhost:11434",
        )

        self.cloud_model = cloud_model

    def route(self, complexity: str) -> ModelRoute:
        complexity = complexity.strip().lower()

        if complexity not in {"low", "medium", "high"}:
            raise ValueError(
                f"Unsupported complexity: {complexity}"
            )

        # Simple tasks use the local model.
        if complexity == "low":
            return ModelRoute(
                model=self.local_model,
                complexity=complexity,
                reason="Low-complexity task assigned to local model.",
            )

        # Medium and high complexity prefer a cloud model.
        if self.cloud_model is not None:
            return ModelRoute(
                model=self.cloud_model,
                complexity=complexity,
                reason="Cloud model selected for stronger reasoning.",
            )

        # Medium tasks can use the local model with a review flag.
        if complexity == "medium":
            return ModelRoute(
                model=self.local_model,
                complexity=complexity,
                requires_human_review=True,
                reason=(
                    "Cloud model unavailable. Using local model "
                    "with human review required."
                ),
            )

        # High-complexity tasks must not silently use the small model.
        raise ModelUnavailableError(
            "High-complexity tasks require a configured cloud model."
        )

