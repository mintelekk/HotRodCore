
import unittest
import json

from types import SimpleNamespace
from unittest.mock import AsyncMock

from agent.tool_agent import ToolAgent
from execution.tools.registry import ToolRegistry
from execution.tools.calculator import CalculatorTool


class TestToolAgent(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.llm = SimpleNamespace(
            generate=AsyncMock()
        )

        self.registry = ToolRegistry()
        self.registry.register(CalculatorTool())

        self.agent = ToolAgent(
            llm=self.llm,
            registry=self.registry,
            max_tool_calls=3,
        )

    def verification_response(
        self,
        completed=True,
        confidence=0.95,
        reasoning="The task was completed successfully.",
        unmet_requirements=None,
    ):
        return SimpleNamespace(
            content=json.dumps({
                "completed": completed,
                "confidence": confidence,
                "reasoning": reasoning,
                "unmet_requirements": unmet_requirements or [],
            })
        )

    async def test_direct_final_answer(self):
        self.llm.generate.side_effect = [
            SimpleNamespace(
                content='{"type": "final", "answer": "Hello!"}'
            ),
            self.verification_response(),
        ]

        result = await self.agent.run("Say hello")

        self.assertTrue(result.success)
        self.assertEqual(result.answer, "Hello!")
        self.assertTrue(result.verification["passed"])

    async def test_invalid_empty_task(self):
        result = await self.agent.run("")

        self.assertFalse(result.success)
        self.assertEqual(
            result.error,
            "Task must be a non-empty string."
        )

        self.llm.generate.assert_not_called()

    async def test_invalid_json(self):
        self.llm.generate.return_value = SimpleNamespace(
            content="This is not valid JSON"
        )

        result = await self.agent.run("Test invalid JSON")

        self.assertFalse(result.success)
        self.assertIn("LLM response error", result.error)

    async def test_missing_tool_arguments(self):
        self.llm.generate.side_effect = [
            SimpleNamespace(
                content=json.dumps({
                    "type": "tool_call",
                    "name": "calculator",
                    "arguments": {
                        "operation": "add",
                        "a": 10,
                    },
                })
            ),
            SimpleNamespace(
                content=json.dumps({
                    "type": "final",
                    "answer": "The calculation could not be completed.",
                })
            ),
            self.verification_response(
                completed=False,
                reasoning="The calculation was not completed.",
                unmet_requirements=["Missing calculator argument b"],
            ),
        ]

        result = await self.agent.run("Calculate something")

        self.assertFalse(result.success)
        self.assertEqual(len(result.tool_calls), 1)
        self.assertFalse(result.verification["passed"])

    async def test_successful_tool_call(self):
        self.llm.generate.side_effect = [
            SimpleNamespace(
                content=json.dumps({
                    "type": "tool_call",
                    "name": "calculator",
                    "arguments": {
                        "operation": "add",
                        "a": 10,
                        "b": 5,
                    },
                })
            ),
            SimpleNamespace(
                content=json.dumps({
                    "type": "final",
                    "answer": "The result is 15.",
                })
            ),
            self.verification_response(
                reasoning="The calculation is correct."
            ),
        ]

        result = await self.agent.run("Calculate 10 + 5")

        self.assertTrue(result.success)
        self.assertEqual(result.answer, "The result is 15.")
        self.assertEqual(len(result.tool_calls), 1)
        self.assertTrue(result.verification["passed"])

    async def test_tool_call_limit(self):
        self.llm.generate.return_value = SimpleNamespace(
            content=json.dumps({
                "type": "tool_call",
                "name": "calculator",
                "arguments": {
                    "operation": "add",
                    "a": 10,
                    "b": 5,
                },
            })
        )

        result = await self.agent.run("Keep calculating")

        self.assertFalse(result.success)
        self.assertIn("Maximum tool call limit", result.error)

    async def test_unknown_tool(self):
        self.llm.generate.side_effect = [
            SimpleNamespace(
                content=json.dumps({
                    "type": "tool_call",
                    "name": "unknown",
                    "arguments": {},
                })
            ),
            SimpleNamespace(
                content=json.dumps({
                    "type": "final",
                    "answer": "The tool was unavailable.",
                })
            ),
            self.verification_response(
                completed=False,
                reasoning="The requested operation was not completed.",
                unmet_requirements=["Requested tool operation"],
            ),
        ]

        result = await self.agent.run("Use an unknown tool")

        self.assertFalse(result.success)
        self.assertEqual(len(result.tool_calls), 1)
        self.assertFalse(result.verification["passed"])


if __name__ == "__main__":
    unittest.main()
