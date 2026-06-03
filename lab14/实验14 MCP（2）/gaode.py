import asyncio
from mcp import ClientSession
from mcp.client.sse import sse_client

async def main():
    url = "https://mcp.amap.com/sse?key=4c0693567bcc3eeb3de4a43c5e6a80b6"
    
    async with sse_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            # 获取并打印高德 MCP 提供的工具列表
            tools = await session.list_tools()
            print("连接成功！高德 MCP 提供的工具列表如下：")
            for tool in tools.tools:
                print(f"- {tool.name}: {tool.description}")

if __name__ == "__main__":
    asyncio.run(main())