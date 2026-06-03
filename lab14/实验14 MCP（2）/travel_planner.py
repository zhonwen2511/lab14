"""
travel_planner.py - 基于高德MCP和LangGraph的智能旅游规划助手
结合Ollama开源大模型，自动生成旅游行程、交通路线、餐饮建议和预算规划
"""
import asyncio
import json
import os
from typing import Annotated, TypedDict
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from mcp import ClientSession
from mcp.client.sse import sse_client

# 高德MCP配置
AMAP_KEY = "4c0693567bcc3eeb3de4a43c5e6a80b6"
AMAP_URL = f"https://mcp.amap.com/sse?key={AMAP_KEY}"

# MCP连接管理器
class MCPConnection:
    """MCP连接管理器，封装高德API调用"""
    
    @staticmethod
    async def call_amap_tool(tool_name: str, arguments: dict) -> dict:
        """
        调用高德MCP工具
        
        Args:
            tool_name: 工具名称（如 maps_weather, maps_text_search 等）
            arguments: 工具参数
        
        Returns:
            dict: API返回的JSON数据
        """
        async with sse_client(AMAP_URL) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(name=tool_name, arguments=arguments)
                return json.loads(result.content[0].text)
    
    @staticmethod
    async def get_weather(city: str) -> str:
        """获取城市天气，返回当天天气状况"""
        data = await MCPConnection.call_amap_tool("maps_weather", {"city": city})
        if "forecasts" in data and len(data["forecasts"]) > 0:
            today = data["forecasts"][0]
            weather = today.get("dayweather", "未知")
            temp = today.get("daytemp_float", "未知")
            return f"{weather}，温度{temp}°C"
        return "未知"
    
    @staticmethod
    async def search_attractions(city: str, keywords: str = "著名景点") -> list:
        """搜索城市景点，返回POI列表"""
        data = await MCPConnection.call_amap_tool("maps_text_search", {
            "keywords": keywords,
            "city": city
        })
        pois = data.get("pois", [])
        return pois[:5]  # 返回前5个
    
    @staticmethod
    async def search_restaurants(location: str, radius: str = "1000") -> list:
        """搜索周边餐饮"""
        data = await MCPConnection.call_amap_tool("maps_around_search", {
            "location": location,
            "keywords": "美食|餐厅",
            "radius": radius
        })
        return data.get("pois", [])[:5]
    
    @staticmethod
    async def get_geo(address: str) -> str:
        """获取地址的经纬度坐标"""
        data = await MCPConnection.call_amap_tool("maps_geo", {"address": address})
        if "results" in data and len(data["results"]) > 0:
            return data["results"][0].get("location", "")
        return ""
    
    @staticmethod
    async def get_transit_route(origin: str, destination: str, city: str) -> dict:
        """获取公共交通路线"""
        origin_geo = await MCPConnection.get_geo(origin)
        dest_geo = await MCPConnection.get_geo(destination)
        if not origin_geo or not dest_geo:
            return {}
        
        return await MCPConnection.call_amap_tool("maps_direction_transit_integrated", {
            "city": city,
            "cityd": city,
            "origin": origin_geo,
            "destination": dest_geo
        })


# 定义LangGraph工具
@tool
def get_weather_info(city: str) -> str:
    """获取目标城市的当天天气信息，帮助决定室内还是室外活动"""
    return asyncio.run(MCPConnection.get_weather(city))

@tool
def search_city_attractions(city: str, attraction_type: str = "著名景点") -> str:
    """
    搜索目标城市的景点信息
    
    Args:
        city: 城市名称
        attraction_type: 景点类型，如"著名景点"、"风景区"、"博物馆"等
    """
    pois = asyncio.run(MCPConnection.search_attractions(city, attraction_type))
    if not pois:
        return f"未找到{city}的相关景点"
    
    result = []
    for i, poi in enumerate(pois, 1):
        name = poi.get("name", "未知")
        address = poi.get("address", "未知地址")
        result.append(f"{i}. {name} - 地址：{address}")
    
    return "\n".join(result)

@tool
def get_location_geo(address: str) -> str:
    """获取地址的经纬度坐标，用于后续交通规划"""
    geo = asyncio.run(MCPConnection.get_geo(address))
    return geo if geo else "无法获取坐标"

@tool
def search_nearby_food(location: str, radius: str = "1000") -> str:
    """搜索指定坐标周边的美食餐厅"""
    pois = asyncio.run(MCPConnection.search_restaurants(location, radius))
    if not pois:
        return "未找到周边美食"
    
    result = []
    for i, poi in enumerate(pois, 1):
        name = poi.get("name", "未知")
        address = poi.get("address", "未知地址")
        result.append(f"{i}. {name} - 地址：{address}")
    
    return "\n".join(result)

@tool
def plan_transit_route(origin: str, destination: str, city: str) -> str:
    """查询两个地点之间的公共交通路线规划"""
    route = asyncio.run(MCPConnection.get_transit_route(origin, destination, city))
    
    if not route or "route" not in route:
        return f"无法获取从{origin}到{destination}的路线"
    
    transits = route["route"].get("transits", [])
    if not transits:
        return f"从{origin}到{destination}暂无公共交通信息"
    
    # 返回第一条路线方案
    first_route = transits[0]
    duration = first_route.get("duration", "未知")
    distance = first_route.get("distance", "未知")
    segments = first_route.get("segments", [])
    
    route_info = [f"路线长度：{distance}米，预计耗时：{int(duration/60)}分钟"]
    
    for seg in segments[:3]:  # 只显示前3段
        bus = seg.get("bus", {})
        if bus:
            buslines = bus.get("buslines", [])
            if buslines:
                line_name = buslines[0].get("name", "未知")
                route_info.append(f"公交：{line_name}")
    
    return "\n".join(route_info)

# 收集所有工具
tools = [get_weather_info, search_city_attractions, get_location_geo, search_nearby_food, plan_transit_route]

# 定义状态类型
class TravelState(TypedDict):
    messages: Annotated[list, add_messages]
    city: str
    days: int
    attractions: str
    daily_plan: str

# 配置LLM
llm = ChatOllama(model="qwen3:8b", base_url="http://localhost:11434").bind_tools(tools)

# 系统提示词
TRAVEL_AGENT_PROMPT = """你是一个专业的旅游规划助手。用户会输入旅游目的地和游玩天数，你需要：

1. 首先使用工具获取相关信息（天气、景点等）
2. 根据信息制定合理的每日行程安排
3. 提供交通路线建议
4. 推荐当地餐饮
5. 给出大致的预算建议

请用结构化的方式输出行程规划，包括：
- 每日时间安排（上午/下午/晚上）
- 景点之间的交通路线
- 餐厅推荐
- 预算估算（交通、门票、餐饮、住宿等）

如果需要查询信息，可以使用提供的工具。"""

def should_continue(state: TravelState) -> str:
    """判断是否需要继续调用工具"""
    messages = state.get("messages", [])
    if not messages:
        return "agent"
    
    last_msg = messages[-1]
    # 如果最后一条消息是AI的且没有tool_calls，结束
    if hasattr(last_msg, 'additional_kwargs'):
        if 'tool_calls' not in last_msg.additional_kwargs:
            return END
    return END

def agent_node(state: TravelState):
    """Agent节点：调用LLM进行决策和生成"""
    print("--- [Agent]: 正在思考和规划...")
    
    # 构建消息列表
    system_msg = SystemMessage(content=TRAVEL_AGENT_PROMPT)
    user_msg = state["messages"][-1] if state["messages"] else HumanMessage(content="开始规划")
    
    response = llm.invoke([system_msg, user_msg])
    
    return {"messages": [response]}

def build_travel_graph():
    """构建旅游规划工作流图"""
    workflow = StateGraph(TravelState)
    
    # 添加节点
    workflow.add_node("agent", agent_node)
    
    # 设置入口和出口
    workflow.add_edge(START, "agent")
    workflow.add_edge("agent", END)
    
    return workflow.compile()

async def generate_travel_plan(city: str, days: int):
    """
    生成旅游规划
    
    Args:
        city: 目标城市
        days: 游玩天数
    """
    print("=" * 60)
    print(f"正在为您规划【{city}】{days}日游行程...")
    print("=" * 60)
    
    # 先获取天气信息
    weather_info = await MCPConnection.get_weather(city)
    print(f"\n当前天气：{weather_info}")
    
    # 搜索景点
    attractions = await MCPConnection.search_attractions(city)
    print(f"\n已获取{city}热门景点信息")
    
    # 构建景点列表
    attractions_text = "\n".join([
        f"{i+1}. {poi.get('name')} - 地址：{poi.get('address')}" 
        for i, poi in enumerate(attractions)
    ])
    
    # 尝试使用Ollama生成行程
    plan_result = None
    try:
        prompt = f"""请为我在{city}规划一个{days}日游的详细行程。

当前天气：{weather_info}

热门景点：
{attractions_text}

请生成一个完整的旅游规划，包括：
1. 每日行程安排（上午/下午/晚上）
2. 各景点之间的交通路线
3. 餐饮推荐
4. 大致预算（按{days}天计算）

请用清晰的中文格式输出。"""
        
        # 调用LangGraph工作流
        app = build_travel_graph()
        result = app.invoke({
            "messages": [HumanMessage(content=prompt)],
            "city": city,
            "days": days,
            "attractions": attractions_text,
            "daily_plan": ""
        })
        plan_result = result["messages"][-1].content
    except Exception as e:
        print(f"\n注意：Ollama服务未运行或模型不可用，使用本地规则生成行程...")
        plan_result = None
    
    # 如果Ollama不可用，使用本地规则生成行程
    if not plan_result:
        plan_result = generate_local_plan(city, days, attractions, weather_info)
    
    print("\n" + "=" * 60)
    print("旅游规划已完成")
    print("=" * 60)
    print(plan_result)


def generate_local_plan(city: str, days: int, attractions: list, weather_info: str) -> str:
    """
    使用本地规则生成旅游行程（当Ollama不可用时）
    """
    plan_lines = []
    plan_lines.append(f"{'='*50}")
    plan_lines.append(f"     {city} {days}日游 - 智能旅游规划")
    plan_lines.append(f"{'='*50}")
    plan_lines.append(f"\n📍 目的地：{city}")
    plan_lines.append(f"📅 游玩天数：{days}天")
    plan_lines.append(f"🌤️ 当地天气：{weather_info}\n")
    
    # 预算估算
    daily_budget = 500  # 基础每日预算
    total_budget = daily_budget * days
    hotel_cost = 300 * days  # 住宿
    food_cost = 150 * days   # 餐饮
    transport_cost = 100 * days  # 交通
    ticket_cost = 200 * days  # 门票
    
    plan_lines.append(f"{'─'*50}")
    plan_lines.append("💰 预算估算")
    plan_lines.append(f"{'─'*50}")
    plan_lines.append(f"  住宿费：约 ¥{hotel_cost}（{days}晚，中档酒店）")
    plan_lines.append(f"  餐饮费：约 ¥{food_cost}（每日约¥150）")
    plan_lines.append(f"  交通费：约 ¥{transport_cost}（公交/地铁）")
    plan_lines.append(f"  门票费：约 ¥{ticket_cost}（景点门票）")
    plan_lines.append(f"  {'─'*50}")
    plan_lines.append(f"  💵 总计预算：约 ¥{total_budget + hotel_cost + ticket_cost}")
    plan_lines.append(f"  （可根据实际情况调整）\n")
    
    # 每日行程
    time_slots = ["上午", "下午", "晚上"]
    activity_types = [
        ["游览核心景点", "周边景点探索", "当地美食体验"],
        ["深度游览景区", "文化场馆参观", "夜景观赏"],
        ["休闲购物", "返程准备", "总结回顾"]
    ]
    
    for day in range(1, days + 1):
        plan_lines.append(f"{'─'*50}")
        plan_lines.append(f"📅 第 {day} 天行程安排")
        plan_lines.append(f"{'─'*50}")
        
        # 为每天分配景点
        poi_index = (day - 1) % len(attractions)
        main_attraction = attractions[poi_index] if attractions else {"name": city, "address": "市中心"}
        
        for i, slot in enumerate(time_slots):
            if i == 0:
                plan_lines.append(f"  ☀️ {slot}：游览【{main_attraction.get('name', '景点')}】")
                plan_lines.append(f"      📍 地址：{main_attraction.get('address', '待定')}")
                # 添加交通建议
                if poi_index > 0:
                    prev_poi = attractions[poi_index - 1]
                    plan_lines.append(f"      🚌 从【{prev_poi.get('name')}】出发，车程约30分钟")
            elif i == 1:
                # 下午：根据天气选择室内或室外
                if "雨" in weather_info or "雪" in weather_info:
                    plan_lines.append(f"  🌧️ {slot}：参观【{city}博物馆】或【美术馆】（室内推荐）")
                else:
                    plan_lines.append(f"  🌤️ {slot}：游览【{city}公园】或【周边风景区】")
                plan_lines.append(f"      📍 可乘坐地铁或公交到达")
            else:
                # 晚上：美食推荐
                plan_lines.append(f"  🌙 {slot}：{city}美食街/商场休闲")
                plan_lines.append(f"      🍜 推荐尝试当地特色美食")
        
        plan_lines.append("")
    
    # 总体建议
    plan_lines.append(f"{'─'*50}")
    plan_lines.append("📌 出行建议")
    plan_lines.append(f"{'─'*50}")
    plan_lines.append("  1. 提前准备好身份证件和手机充电器")
    plan_lines.append("  2. 关注当地天气预报，携带雨具或防晒用品")
    plan_lines.append("  3. 提前在手机安装高德地图方便导航")
    plan_lines.append("  4. 旺季景点需提前预约门票")
    plan_lines.append("  5. 尝试使用公共交通，环保又经济")
    plan_lines.append("")
    plan_lines.append(f"{'='*50}")
    plan_lines.append("祝您旅途愉快！")
    plan_lines.append(f"{'='*50}")
    
    return "\n".join(plan_lines)


if __name__ == "__main__":
    # 示例：规划上海3日游
    asyncio.run(generate_travel_plan("上海", 3))
