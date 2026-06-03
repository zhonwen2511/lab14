# 简单一日游规划
# 用于规划一个简单的城市一日游路线，包括上午、中午、下午的景点。
# 使用高德MCP服务，通过调用工具来实现。
import asyncio
import json
from mcp import ClientSession
from mcp.client.sse import sse_client

async def generate_itinerary(city_name: str):
    url = "https://mcp.amap.com/sse?key=4c0693567bcc3eeb3de4a43c5e6a80b6"
    
    async with sse_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            
            print(f"正在为您规划【{city_name}】一日游路线...\n")
            
            # 1. 搜索城市核心景点列表
            attraction_result = await session.call_tool(
                name="maps_text_search",
                arguments={"keywords": f"{city_name}著名景点", "city": city_name}
            )
            attraction_data = json.loads(attraction_result.content[0].text)
            first_poi = attraction_data["pois"][0]
            start_name = first_poi["name"]
            start_address = first_poi["address"]
            
            print(f"【上午行程】建议游览核心地标：{start_name}")
            print(f"详细地址：{start_address}")
            
            # 2. 中间桥梁：将上午景点的地址转换为经纬度坐标
            geo_result = await session.call_tool(
                name="maps_geo",
                arguments={"address": f"{city_name}{start_name}"}
            )
            geo_data = json.loads(geo_result.content[0].text)
            start_location = geo_data["results"][0]["location"]
            
            # 3. 搜索该坐标周边的美食（中午午餐）
            food_result = await session.call_tool(
                name="maps_around_search",
                arguments={"location": start_location, "keywords": "美食", "radius": "2000"}
            )
            food_data = json.loads(food_result.content[0].text)
            lunch_poi = food_data["pois"][0]
            
            print(f"\n【中午午餐】推荐在景点附近就餐：{lunch_poi['name']}")
            print(f"特色地址：{lunch_poi['address']}")
            
            # 4. 搜索该坐标周边的休闲娱乐或公园（下午行程）
            afternoon_result = await session.call_tool(
                name="maps_around_search",
                arguments={"location": start_location, "keywords": "公园|娱乐", "radius": "2000"}
            )
            afternoon_data = json.loads(afternoon_result.content[0].text)
            
            next_poi = afternoon_data["pois"][0]
            if next_poi["name"] == start_name and len(afternoon_data["pois"]) > 1:
                next_poi = afternoon_data["pois"][1]
                
            print(f"\n【下午行程】周边休闲游玩：{next_poi['name']}")
            print(f"游玩地址：{next_poi['address']}")

if __name__ == "__main__":
    asyncio.run(generate_itinerary("广州"))