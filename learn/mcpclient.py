from fastmcp import Client
import asyncio

client = Client("https://mcp.neon.tech/mcp")



async def main():
    async with client:
        tools = await client.list_tools()

        print(tools)
       


asyncio.run(main())