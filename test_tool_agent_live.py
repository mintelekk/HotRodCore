import asyncio

from agent.models.local_llm import LocalLLM
from agent.tool_agent import ToolAgent
from execution.tools import ToolRegistry, CalculatorTool


async def main():
    llm = LocalLLM(model="qwen3.5:4b")

    registry = ToolRegistry()
    registry.register(CalculatorTool())

    agent = ToolAgent(
        llm=llm,
        registry=registry,
        max_tool_calls=3,
    )

    result = await agent.run(
        "Calculate 125 multiplied by 8, then explain the result."
    )

    print("\nSUCCESS:", result.success)
    print("ANSWER:", result.answer)
    print("TOOL CALLS:", result.tool_calls)
    print("ERROR:", result.error)


if __name__ == "__main__":
    asyncio.run(main())
