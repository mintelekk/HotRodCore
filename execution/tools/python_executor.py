
from execution.tools.base import BaseTool, ToolResult
from execution.sandbox.docker_executor import DockerExecutor


class PythonExecutorTool(BaseTool):
    def __init__(self, executor=None):
        self.executor = executor or DockerExecutor()

    @property
    def name(self):
        return "python_executor"

    @property
    def description(self):
        return (
            "Execute Python code in an isolated Docker container. "
            "Use this for calculations, data processing, and Python programming."
        )

    @property
    def input_schema(self):
        return {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Python source code to execute."
                }
            },
            "required": ["code"]
        }

    async def execute(self, arguments: dict) -> ToolResult:
        return await self.executor.execute(arguments["code"])

