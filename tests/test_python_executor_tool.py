
import unittest
from unittest.mock import AsyncMock

from execution.tools.base import ToolResult
from execution.tools.python_executor import PythonExecutorTool


class TestPythonExecutorTool(unittest.IsolatedAsyncioTestCase):

    async def test_tool_properties(self):
        tool = PythonExecutorTool()

        self.assertEqual(tool.name, "python_executor")
        self.assertIn("Python", tool.description)
        self.assertEqual(tool.input_schema["required"], ["code"])

    async def test_successful_execution(self):
        executor = AsyncMock()
        executor.execute.return_value = ToolResult(
            success=True,
            output="5\n"
        )

        tool = PythonExecutorTool(executor)

        result = await tool.run({"code": "print(2 + 3)"})

        self.assertTrue(result.success)
        self.assertEqual(result.output, "5\n")
        executor.execute.assert_awaited_once_with("print(2 + 3)")

    async def test_failed_execution(self):
        executor = AsyncMock()
        executor.execute.return_value = ToolResult(
            success=False,
            error="SyntaxError"
        )

        tool = PythonExecutorTool(executor)

        result = await tool.run({"code": "print("})

        self.assertFalse(result.success)
        self.assertEqual(result.error, "SyntaxError")

    async def test_missing_code(self):
        tool = PythonExecutorTool()

        result = await tool.run({})

        self.assertFalse(result.success)
        self.assertIn("Missing required arguments", result.error)


if __name__ == "__main__":
    unittest.main()

