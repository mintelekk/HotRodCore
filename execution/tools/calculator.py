
from execution.tools.base import BaseTool, ToolResult


class CalculatorTool(BaseTool):
    """Performs basic mathematical calculations."""

    @property
    def name(self) -> str:
        return "calculator"

    @property
    def description(self) -> str:
        return "Performs addition, subtraction, multiplication, and division."

    @property
    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "operation": {
                    "type": "string",
                    "enum": ["add", "subtract", "multiply", "divide"],
                },
                "a": {"type": "number"},
                "b": {"type": "number"},
            },
            "required": ["operation", "a", "b"],
            "additionalProperties": False,
        }

    async def execute(self, arguments: dict) -> ToolResult:
        operation = arguments["operation"]
        a = arguments["a"]
        b = arguments["b"]

        if operation == "add":
            result = a + b

        elif operation == "subtract":
            result = a - b

        elif operation == "multiply":
            result = a * b

        elif operation == "divide":
            if b == 0:
                return ToolResult(
                    success=False,
                    error="Division by zero is not allowed.",
                )

            result = a / b

        else:
            return ToolResult(
                success=False,
                error=f"Unsupported operation: {operation}",
            )

        return ToolResult(
            success=True,
            output=result,
            metadata={
                "operation": operation,
                "inputs": [a, b],
            },
        )

