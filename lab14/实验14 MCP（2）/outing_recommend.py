"""
outing_recommend.py - 基于降雨预测的动态景点推荐程序
根据天气状况动态选择室内或室外景点进行推荐
使用高德MCP服务实现智能出行推荐
"""
import asyncio
import json
from mcp import ClientSession
from mcp.client.sse import sse_client

# 室外景点关键字
OUTDOOR_KEYWORDS = "风景区|公园|植物园|动物园"
# 室内景点关键字
INDOOR_KEYWORDS = "博物馆|美术馆|电影院|商场"

async def get_weather(city_name: str):
    """
    获取城市天气状况
    
    Args:
        city_name: 城市名称
    
    Returns:
        str: 天气状况描述
    """
    url = "https://mcp.amap.com/sse?key=4c0693567bcc3eeb3de4a43c5e6a80b6"
    
    async with sse_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            
            result = await session.call_tool(
                name="maps_weather", 
                arguments={"city": city_name}
            )
            
            weather_data = json.loads(result.content[0].text)
            if weather_data.get("weather"):
                return weather_data["weather"].get("dayweather", "未知")
            return "未知"

async def search_pois(city_name: str, keywords: str):
    """
    搜索城市中的POI地点
    
    Args:
        city_name: 城市名称
        keywords: 搜索关键字
    
    Returns:
        list: POI列表
    """
    url = "https://mcp.amap.com/sse?key=4c0693567bcc3eeb3de4a43c5e6a80b6"
    
    async with sse_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            
            result = await session.call_tool(
                name="maps_text_search",
                arguments={"keywords": keywords, "city": city_name}
            )
            
            pois_data = json.loads(result.content[0].text)
            return pois_data.get("pois", [])

async def outing_recommend(city_name: str):
    """
    主函数：根据天气动态推荐景点
    
    Args:
        city_name: 目标城市名称
    """
    print("=" * 50)
    print(f"今日去哪 - {city_name}出行推荐")
    print("=" * 50)
    
    # 步骤一：环境感知 - 获取天气状况
    print("\n【步骤一】正在获取天气信息...")
    weather = await get_weather(city_name)
    print(f"当前天气：{weather}")
    
    # 步骤二：决策路由 - 根据天气选择关键字
    print("\n【步骤二】正在分析出行方案...")
    if weather in ["晴", "多云"]:
        keywords = OUTDOOR_KEYWORDS
        plan_type = "室外"
        print(f"天气宜人，选择【室外】休闲方案")
    else:
        keywords = INDOOR_KEYWORDS
        plan_type = "室内"
        print(f"天气不佳，选择【室内】休闲方案")
    
    # 步骤三：精准推荐 - 搜索POI
    print(f"\n【步骤三】正在搜索{plan_type}景点...")
    pois = await search_pois(city_name, keywords)
    
    # 步骤四：终端呈现 - 显示推荐结果
    print("\n" + "=" * 50)
    print(f"外出休闲推荐方案 - {city_name}")
    print("=" * 50)
    
    if pois:
        # 只显示前3个推荐
        top_pois = pois[:3]
        for index, poi in enumerate(top_pois, 1):
            name = poi.get("name", "未知名称")
            address = poi.get("address", "未知地址")
            print(f"\n推荐 {index}: {name}")
            print(f"   地址: {address}")
    else:
        print("抱歉，暂未找到相关推荐地点")
    
    print("\n" + "=" * 50)
    print("推荐完成，祝您出行愉快！")
    print("=" * 50)

if __name__ == "__main__":
    # 示例：查询上海的推荐
    asyncio.run(outing_recommend("上海"))
