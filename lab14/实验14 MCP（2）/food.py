import asyncio
import json
from mcp import ClientSession
from mcp.client.sse import sse_client

async def search_nearby_food(city_and_address: str):
    url = "https://mcp.amap.com/sse?key=4c0693567bcc3eeb3de4a43c5e6a80b6"
    
    async with sse_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            
            # 1. 获取地理编码
            geo_result = await session.call_tool(
                name="maps_geo",
                arguments={"address": city_and_address}
            )
            geo_data = json.loads(geo_result.content[0].text)
            location = geo_data["results"][0]["location"]
            print(f"【{city_and_address}】的经纬度坐标为: {location}\n")
            
            # 2. 查询周边美食
            around_result = await session.call_tool(
                name="maps_around_search",
                arguments={
                    "location": location,
                    "keywords": "美食",
                    "radius": "1000"
                }
            )
            
            # 3. 解析并美化输出 POI 数据
            around_data = json.loads(around_result.content[0].text)
            print(f"【{city_and_address}】周边 1 公里内的美食推荐：")
            
            for index, poi in enumerate(around_data.get("pois", []), 1):
                name = poi.get("name", "未知商户")
                address = poi.get("address", "未知地址")
                print(f"{index}. 店名：{name} | 地址：{address}")

if __name__ == "__main__":
    asyncio.run(search_nearby_food("广州软件学院"))