
from copy import deepcopy

from execution.tools.base import BaseTool, ToolResult


class ToolRegistry:
    """Manages the tools available to the HotRodCore agent."""

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool with the registry."""

        if not isinstance(tool, BaseTool):
            raise TypeError("Registered tools must inherit from BaseTool.")

        name = tool.name

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Tool name must be a non-empty string.")

        if name in self._tools:
            raise ValueError(f"Tool '{name}' is already registered.")

        if not isinstance(tool.description, str) or not tool.description.strip():
            raise ValueError("Tool description must be a non-empty string.")

        schema = tool.input_schema

        if not isinstance(schema, dict) or schema.get("type") != "object":
            raise ValueError("Tool input schema must describe an object.")

        self._tools[name] = tool

    def unregister(self, name: str) -> None:
        """Remove a registered tool."""

        if name not in self._tools:
            raise KeyError(f"Tool '{name}' is not registered.")

        del self._tools[name]

    def get(self, name: str) -> BaseTool:
        """Retrieve a tool by its name."""

        if name not in self._tools:
            raise KeyError(f"Tool '{name}' is not registered.")

        return self._tools[name]

    def has_tool(self, name: str) -> bool:
        """Check whether a tool is registered."""

        return name in self._tools

    def list_tools(self) -> list[dict]:
        """Return descriptions and schemas for all registered tools."""

        return [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": deepcopy(tool.input_schema),
            }
            for tool in self._tools.values()
        ]

    async def execute(self, name: str, arguments: dict) -> ToolResult:
        """Find and execute a tool by name."""

        try:
            tool = self.get(name)
        except KeyError as exc:
            return ToolResult(
                success=False,
                error=str(exc),
                metadata={"tool": name},
            )

        return await tool.run(arguments)

    def __len__(self) -> int:
        """Return the number of registered tools."""

        return len(self._tools)

