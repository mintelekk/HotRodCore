
import json
from dataclasses import dataclass, field
from typing import Any

from execution.tools.registry import ToolRegistry
from agent.verifier import ExecutionVerifier
from agent.task_verifier import TaskVerifier
@dataclass
class ToolAgentResult:
    """Final result of an agent execution."""

    success: bool
    answer: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    verification: dict | None = None

class ToolAgent:
    """
    Connects an LLM to TaskCore's registered execution tools.

    The LLM selects tools using structured JSON responses.
    The registry validates and executes each requested tool.
    """

    def __init__(self, llm, registry: ToolRegistry, max_tool_calls: int = 5):
        if max_tool_calls < 1:
            raise ValueError("max_tool_calls must be at least 1.")

        self.llm = llm
        self.registry = registry
        self.max_tool_calls = max_tool_calls
        self.verifier = ExecutionVerifier()
        self.task_verifier = TaskVerifier(llm)
    async def run(self, task: str) -> ToolAgentResult:
        """Execute a task using an LLM and available tools."""

        if not isinstance(task, str) or not task.strip():
            return ToolAgentResult(
                success=False,
                error="Task must be a non-empty string.",
            )

        available_tools = self.registry.list_tools()
        history = []
        executed_tools = []

        for iteration in range(self.max_tool_calls + 1):

            prompt = self._build_prompt(
                task=task,
                available_tools=available_tools,
                history=history,
            )

            try:
                response = await self.llm.generate(prompt)
                content = response.content

                if not isinstance(content, str):
                    raise TypeError("LLM response content must be a string.")

                decision = self._parse_response(content)

            except Exception as exc:
                return ToolAgentResult(
                    success=False,
                    tool_calls=executed_tools,
                    error=f"LLM response error: {exc}",
                )

            decision_type = decision.get("type")

            if decision_type == "final":
                answer = decision.get("answer")

                if not isinstance(answer, str) or not answer.strip():
                    return ToolAgentResult(
                        success=False,
                        tool_calls=executed_tools,
                        error="LLM returned an empty final answer.",
                    )

                try:
                    report = await self.task_verifier.verify(
                        task=task,
                        answer=answer,
                        execution_history=executed_tools,
                    )
                except Exception as exc:
                    return ToolAgentResult(
                        success=False,
                        answer=answer,
                        tool_calls=executed_tools,
                        error=f"Task verification error: {exc}",
                    )

                return ToolAgentResult(
                    success=report.passed,
                    answer=answer,
                    tool_calls=executed_tools,
                    error=None if report.passed else report.reasoning,
                    verification={
                        "passed": report.passed,
                        "confidence": report.confidence,
                        "reasoning": report.reasoning,
                        "unmet_requirements": report.unmet_requirements,
                    },
                )

            if decision_type == "tool_call":

                if iteration >= self.max_tool_calls:
                    break

                name = decision.get("name")
                arguments = decision.get("arguments")

                if not isinstance(name, str) or not isinstance(arguments, dict):
                    return ToolAgentResult(
                        success=False,
                        tool_calls=executed_tools,
                        error="Invalid tool call structure.",
                    )

                result = await self.registry.execute(name, arguments)

                verification = self.verifier.verify(result)

                tool_record = {
                    "name": name,
                    "arguments": arguments,
                    "result": result.to_dict(),
                    "verification": {
                        "passed": verification.passed,
                        "checks": verification.checks,
                        "failures": verification.failures,
                    },
                }

                executed_tools.append(tool_record)
                history.append(tool_record)
            else:
                return ToolAgentResult(
                    success=False,
                    tool_calls=executed_tools,
                    error=f"Unknown LLM response type: {decision_type}",
                )

        return ToolAgentResult(
            success=False,
            tool_calls=executed_tools,
            error=f"Maximum tool call limit ({self.max_tool_calls}) reached.",
        )

    def _build_prompt(
        self,
        task: str,
        available_tools: list[dict],
        history: list[dict],
    ) -> str:
        """Build the prompt containing tool definitions and execution history."""

        tools_json = json.dumps(available_tools, indent=2)
        history_json = json.dumps(history, indent=2, default=str)

        return f"""
You are TaskCore, an autonomous AI task execution agent.

Your job is to complete the user's task using the available tools.

AVAILABLE TOOLS:
{tools_json}

EXECUTION HISTORY:
{history_json}

USER TASK:
{task}

INSTRUCTIONS:

1. Examine the task and available tools.
2. If you need a tool, select one and provide its arguments.
3. Review previous tool results before deciding what to do next.
4. If a tool fails, consider whether another attempt or approach is appropriate.
5. When the task is complete, provide a final answer.
6. Never claim that an operation succeeded unless its tool result confirms success.
7. Only call tools listed in AVAILABLE TOOLS.

You MUST respond with exactly one JSON object.

To call a tool:
{{
    "type": "tool_call",
    "name": "calculator",
    "arguments": {{
        "operation": "add",
        "a": 10,
        "b": 5
    }}
}}

To finish:
{{
    "type": "final",
    "answer": "The result is 15."
}}

Do not include Markdown code fences or additional commentary.
"""

    @staticmethod
    def _parse_response(content: str) -> dict:
        """Extract and validate a JSON decision from the LLM response."""
        print("\n--- RAW LLM RESPONSE ---")
        print(repr(content))
        print("--- END RAW RESPONSE ---\n")
        content = content.strip()
        if content.startswith("```"):
            lines = content.splitlines()

            if lines[-1].strip() == "```":
                lines = lines[1:-1]

            content = "\n".join(lines)

            if content.startswith("json"):
                content = content[4:].strip()

        try:
            decision = json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")

            if start == -1 or end == -1 or end <= start:
                raise ValueError("LLM did not return valid JSON.")

            decision = json.loads(content[start:end + 1])

        if not isinstance(decision, dict):
            raise ValueError("LLM response must be a JSON object.")

        return decision

