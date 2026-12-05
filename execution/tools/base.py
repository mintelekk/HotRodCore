
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    """Standardized result returned by a HotRodCore tool."""

    success: bool
    output: Any = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.success and self.error is not None:
            raise ValueError("Successful results cannot contain an error.")

        if not self.success and not self.error:
            raise ValueError("Failed results must contain an error.")

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "output": self.output,
            "error": self.error,
            "metadata": self.metadata,
        }


class BaseTool(ABC):
    """Abstract interface for all HotRodCore execution tools."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique tool identifier."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Description of the tool's capabilities."""
        pass

    @property
    @abstractmethod
    def input_schema(self) -> dict:
        """JSON Schema describing accepted input."""
        pass

    @abstractmethod
    async def execute(self, arguments: dict) -> ToolResult:
        """Execute the tool asynchronously."""
        pass

    def validate_arguments(self, arguments: dict) -> None:
        """Basic validation of the arguments container."""

        if not isinstance(arguments, dict):
            raise TypeError("Tool arguments must be a dictionary.")

        schema = self.input_schema

        if not isinstance(schema, dict):
            raise TypeError("Tool input_schema must be a dictionary.")

        if schema.get("type") != "object":
            raise ValueError("Tool input_schema must have type 'object'.")

        properties = schema.get("properties", {})
        required = schema.get("required", [])

        if not isinstance(properties, dict):
            raise ValueError("Schema properties must be a dictionary.")

        if not isinstance(required, list):
            raise ValueError("Schema required must be a list.")

        unknown = set(arguments) - set(properties)

        if unknown:
            raise ValueError(
                f"Unexpected arguments: {sorted(unknown)}"
            )

        missing = set(required) - set(arguments)

        if missing:
            raise ValueError(
                f"Missing required arguments: {sorted(missing)}"
            )

    async def run(self, arguments: dict) -> ToolResult:
        """
        Public execution entry point.

        Validates input, executes the tool, and standardizes
        unexpected execution failures.
        """

        try:
            self.validate_arguments(arguments)
            result = await self.execute(arguments)

            if not isinstance(result, ToolResult):
                raise TypeError(
                    "Tool execute() must return a ToolResult."
                )

            return result

        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"{type(exc).__name__}: {exc}",
                metadata={"tool": self.name},
            )

