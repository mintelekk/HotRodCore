
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from agent.tool_agent import ToolAgent
from execution.tools import ToolRegistry, CalculatorTool
from execution.tools.python_executor import PythonExecutorTool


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

    async def test_invalid_empty_task(self):
        result = await self.agent.run(" ")

        self.assertFalse(result.success)
        self.assertIn("non-empty", result.error)

    async def test_direct_final_answer(self):
        self.llm.generate.return_value = SimpleNamespace(
            content='{"type": "final", "answer": "Hello!"}'
        )

        result = await self.agent.run("Say hello")

        self.assertTrue(result.success)
        self.assertEqual(result.answer, "Hello!")
        self.assertEqual(len(result.tool_calls), 0)

    async def test_successful_tool_call(self):
        self.llm.generate.side_effect = [
            SimpleNamespace(
                content='''
                {
                    "type": "tool_call",
                    "name": "calculator",
                    "arguments": {
                        "operation": "add",
                        "a": 10,
                        "b": 5
                    }
                }
                '''
            ),
            SimpleNamespace(
                content='{"type": "final", "answer": "The result is 15."}'
            ),
        ]

        result = await self.agent.run("Calculate 10 + 5")

        self.assertTrue(result.success)
        self.assertEqual(result.answer, "The result is 15.")
        self.assertEqual(len(result.tool_calls), 1)

        self.assertEqual(
            result.tool_calls[0]["result"]["output"],
            15,
        )

    async def test_unknown_tool(self):
        self.llm.generate.return_value = SimpleNamespace(
            content='''
            {
                "type": "tool_call",
                "name": "unknown",
                "arguments": {}
            }
            '''
        )

        self.llm.generate.side_effect = [
            SimpleNamespace(
                content='''
                {
                    "type": "tool_call",
                    "name": "unknown",
                    "arguments": {}
                }
                '''
            ),
            SimpleNamespace(
                content='{"type": "final", "answer": "The tool was unavailable."}'
            ),
        ]

        result = await self.agent.run("Use an unknown tool")

        self.assertTrue(result.success)
        self.assertFalse(
            result.tool_calls[0]["result"]["success"]
        )

    async def test_invalid_json(self):
        self.llm.generate.return_value = SimpleNamespace(
            content="This is not JSON."
        )

        result = await self.agent.run("Do something")

        self.assertFalse(result.success)
        self.assertIn("valid JSON", result.error)

    async def test_tool_call_limit(self):
        self.llm.generate.return_value = SimpleNamespace(
            content='''
            {
                "type": "tool_call",
                "name": "calculator",
                "arguments": {
                    "operation": "add",
                    "a": 1,
                    "b": 2
                }
            }
            '''
        )

        result = await self.agent.run("Keep calculating")

        self.assertFalse(result.success)
        self.assertEqual(len(result.tool_calls), 3)
        self.assertIn("Maximum tool call limit", result.error)

    async def test_missing_tool_arguments(self):
        self.llm.generate.return_value = SimpleNamespace(
            content='''
            {
                "type": "tool_call",
                "name": "calculator",
                "arguments": {
                    "operation": "add",
                    "a": 10
                }
            }
            '''
        )

        self.llm.generate.side_effect = [
            self.llm.generate.return_value,
            SimpleNamespace(
                content='{"type": "final", "answer": "The calculation could not be completed."}'
            ),
        ]

        result = await self.agent.run("Calculate something")

        self.assertTrue(result.success)
        self.assertFalse(
            result.tool_calls[0]["result"]["success"]
        )


if __name__ == "__main__":
    unittest.main()

