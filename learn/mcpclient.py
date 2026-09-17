from fastmcp import Client
import asyncio

client = Client("http://127.0.0.1:8000/mcp")



async def main():
    async with client:
        tools = await client.list_tools()
        result = await client.call_tool(tools[0].name)

        print(tools)
        print(result)


asyncio.run(main())