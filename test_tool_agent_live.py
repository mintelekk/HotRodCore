import asyncio

from agent.models.local_llm import LocalLLM
from agent.tool_agent import ToolAgent
from execution.tools import ToolRegistry, CalculatorTool
from execution.tools.python_executor import PythonExecutorTool

async def main():
    llm = LocalLLM(model="qwen3.5:4b")

    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(PythonExecutorTool())
    agent = ToolAgent(
        llm=llm,
        registry=registry,
        max_tool_calls=3,
    )

    result = await agent.run(
        "Use Python to generate the first 15 Fibonacci numbers. "
        "Print the resulting list and explain the output."
    )

    print("\nSUCCESS:", result.success)
    print("ANSWER:", result.answer)
    print("TOOL CALLS:", result.tool_calls)
    print("ERROR:", result.error)


if __name__ == "__main__":
    asyncio.run(main())
