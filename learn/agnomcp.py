
from agno.agent import Agent
from agno.models.openai.like import OpenAILike
from agno.models.ollama import Ollama
from agno.tools.mcp import MCPTools
from agno.tools.youtube import YouTubeTools
from agno.models.groq import Groq

import asyncio


async def main():
    mcp_toolkit = MCPTools(
        url="http://127.0.0.1:2785/mcp",
        transport="streamable-http",
        headers={
            "X-API-Key":"owa_k1_4ee282b2407de265f1243dcc2ea439073566895e3172f039380017ce270db3a6"
        }
    )

    await mcp_toolkit.connect()

    '''agent = Agent(
        model=Ollama(
            id="lfm3"
        ),
        tools=[mcp_toolkit, YouTubeTools()],
        markdown=True
    )'''
    agent = Agent(
        model=Groq(
            id="openai/gpt-oss-120b"
        ),
        tools=[mcp_toolkit],
        markdown=True

    )

    print("\nAgent is ready! Type 'exit' or 'quit' to stop.\n")

    try:
        while True:
            user_input = input("You: ").strip()

            if user_input.lower() in ["exit", "quit"]:
                print("Exiting chat...")
                break

            if not user_input:
                continue

            print("\nAssistant: ", end="", flush=True)

            await agent.aprint_response(user_input)

            print("\n")

    finally:
        await mcp_toolkit.close()


if __name__ == "__main__":
    asyncio.run(main())
