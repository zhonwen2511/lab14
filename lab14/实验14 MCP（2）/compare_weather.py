"""
compare_weather.py - 多城市天气对比程序
使用高德MCP服务查询多个城市的天气，并以表格形式展示对比结果
"""
import asyncio
import json
from mcp import ClientSession
from mcp.client.sse import sse_client

async def get_city_weather(city_name: str):
    """
    获取单个城市的天气信息
    
    Args:
        city_name: 城市名称
    
    Returns:
        dict: 包含天气状况和温度的字典
    """
    url = "https://mcp.amap.com/sse?key=4c0693567bcc3eeb3de4a43c5e6a80b6"
    
    async with sse_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            
            # 调用天气查询工具
            result = await session.call_tool(
                name="maps_weather", 
                arguments={"city": city_name}
            )
            
            # 解析天气数据
            weather_data = json.loads(result.content[0].text)
            
            # 获取当天天气预报（forecasts数组第一个元素）
            if "forecasts" in weather_data and len(weather_data["forecasts"]) > 0:
                today = weather_data["forecasts"][0]
                day_weather = today.get("dayweather", "未知")
                day_temp = today.get("daytemp_float", today.get("daytemp", "未知"))
                return {
                    "city": city_name,
                    "weather": day_weather,
                    "temperature": day_temp
                }
            return {"city": city_name, "weather": "未知", "temperature": "未知"}

async def compare_weather():
    """
    主函数：查询多个城市天气并输出对比表格
    """
    # 定义城市列表
    cities = ["北京", "上海", "广州", "深圳"]
    
    print("=" * 50)
    print("多城市天气对比")
    print("=" * 50)
    
    # 依次查询每个城市的天气
    results = []
    for city in cities:
        try:
            weather_info = await get_city_weather(city)
            results.append(weather_info)
            print(f"已查询: {city}")
            # 增加延迟避免连接过快
            await asyncio.sleep(1)
        except Exception as e:
            print(f"查询{city}失败: {e}")
            results.append({"city": city, "weather": "查询失败", "temperature": "N/A"})
    
    # 输出对比表格
    print("\n" + "=" * 50)
    print("天气对比表格")
    print("=" * 50)
    print(f"{'城市名称':<10} {'天气状况':<10} {'温度(°C)':<10}")
    print("-" * 30)
    
    for item in results:
        print(f"{item['city']:<10} {item['weather']:<10} {item['temperature']:<10}")
    
    print("-" * 30)
    print(f"共查询 {len(results)} 个城市")

if __name__ == "__main__":
    asyncio.run(compare_weather())
