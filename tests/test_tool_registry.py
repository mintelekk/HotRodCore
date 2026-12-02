
import unittest

from execution.tools import ToolRegistry, CalculatorTool, ToolResult


class TestToolRegistry(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.registry = ToolRegistry()
        self.calculator = CalculatorTool()

    def test_register_tool(self):
        self.registry.register(self.calculator)

        self.assertEqual(len(self.registry), 1)
        self.assertTrue(self.registry.has_tool("calculator"))

    def test_duplicate_registration(self):
        self.registry.register(self.calculator)

        with self.assertRaises(ValueError):
            self.registry.register(self.calculator)

    def test_invalid_tool(self):
        with self.assertRaises(TypeError):
            self.registry.register("calculator")

    def test_get_tool(self):
        self.registry.register(self.calculator)

        tool = self.registry.get("calculator")

        self.assertIs(tool, self.calculator)

    def test_get_missing_tool(self):
        with self.assertRaises(KeyError):
            self.registry.get("missing")

    def test_unregister_tool(self):
        self.registry.register(self.calculator)
        self.registry.unregister("calculator")

        self.assertEqual(len(self.registry), 0)
        self.assertFalse(self.registry.has_tool("calculator"))

    def test_unregister_missing_tool(self):
        with self.assertRaises(KeyError):
            self.registry.unregister("missing")

    def test_list_tools(self):
        self.registry.register(self.calculator)

        tools = self.registry.list_tools()

        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0]["name"], "calculator")
        self.assertIn("input_schema", tools[0])

    async def test_execute_tool(self):
        self.registry.register(self.calculator)

        result = await self.registry.execute(
            "calculator",
            {
                "operation": "add",
                "a": 10,
                "b": 5,
            },
        )

        self.assertTrue(result.success)
        self.assertEqual(result.output, 15)

    async def test_execute_missing_tool(self):
        result = await self.registry.execute(
            "missing",
            {},
        )

        self.assertFalse(result.success)
        self.assertIn("not registered", result.error)

    async def test_execute_invalid_arguments(self):
        self.registry.register(self.calculator)

        result = await self.registry.execute(
            "calculator",
            {
                "operation": "add",
                "a": 10,
            },
        )

        self.assertFalse(result.success)
        self.assertIn("Missing required arguments", result.error)

    def test_schema_is_protected(self):
        self.registry.register(self.calculator)

        tools = self.registry.list_tools()
        tools[0]["input_schema"]["properties"].clear()

        original = self.registry.list_tools()

        self.assertIn("operation", original[0]["input_schema"]["properties"])


if __name__ == "__main__":
    unittest.main()

