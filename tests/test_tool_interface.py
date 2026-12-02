
import unittest
import asyncio

from execution.tools.base import BaseTool, ToolResult
from execution.tools.calculator import CalculatorTool


class TestToolInterface(unittest.TestCase):

    def setUp(self):
        self.tool = CalculatorTool()

    def test_tool_properties(self):
        self.assertEqual(self.tool.name, "calculator")
        self.assertTrue(self.tool.description)
        self.assertEqual(self.tool.input_schema["type"], "object")

    def test_successful_execution(self):
        result = asyncio.run(
            self.tool.run({
                "operation": "add",
                "a": 10,
                "b": 5,
            })
        )

        self.assertTrue(result.success)
        self.assertEqual(result.output, 15)

    def test_subtraction(self):
        result = asyncio.run(
            self.tool.run({
                "operation": "subtract",
                "a": 10,
                "b": 4,
            })
        )

        self.assertEqual(result.output, 6)

    def test_multiplication(self):
        result = asyncio.run(
            self.tool.run({
                "operation": "multiply",
                "a": 5,
                "b": 4,
            })
        )

        self.assertEqual(result.output, 20)

    def test_division(self):
        result = asyncio.run(
            self.tool.run({
                "operation": "divide",
                "a": 20,
                "b": 4,
            })
        )

        self.assertEqual(result.output, 5)

    def test_division_by_zero(self):
        result = asyncio.run(
            self.tool.run({
                "operation": "divide",
                "a": 10,
                "b": 0,
            })
        )

        self.assertFalse(result.success)
        self.assertIn("zero", result.error)

    def test_missing_argument(self):
        result = asyncio.run(
            self.tool.run({
                "operation": "add",
                "a": 10,
            })
        )

        self.assertFalse(result.success)
        self.assertIn("Missing required arguments", result.error)

    def test_unexpected_argument(self):
        result = asyncio.run(
            self.tool.run({
                "operation": "add",
                "a": 10,
                "b": 5,
                "extra": 100,
            })
        )

        self.assertFalse(result.success)
        self.assertIn("Unexpected arguments", result.error)

    def test_invalid_operation(self):
        result = asyncio.run(
            self.tool.run({
                "operation": "power",
                "a": 2,
                "b": 3,
            })
        )

        self.assertFalse(result.success)

    def test_result_serialization(self):
        result = ToolResult(
            success=True,
            output=15,
            metadata={"tool": "calculator"},
        )

        data = result.to_dict()

        self.assertEqual(data["output"], 15)
        self.assertTrue(data["success"])


if __name__ == "__main__":
    unittest.main()

