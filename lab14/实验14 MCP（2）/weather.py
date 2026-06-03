import asyncio
from mcp import ClientSession
from mcp.client.sse import sse_client

async def get_weather(city_name: str):
    url = "https://mcp.amap.com/sse?key=4c0693567bcc3eeb3de4a43c5e6a80b6"
    
    async with sse_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            
            # 调用高德的天气查询工具，传入城市参数
            result = await session.call_tool(
                name="maps_weather", 
                arguments={"city": city_name}
            )
            
            print(f"{city_name}的天气查询结果：")
            for content in result.content:
                print(content.text)

if __name__ == "__main__":
    # 示例查询“广州”
    asyncio.run(get_weather("广州"))