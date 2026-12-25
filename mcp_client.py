"""Async MCP connections, isolated by provider to avoid cascading failures."""
import asyncio
import sys
from urllib.parse import urlencode

from langchain_mcp_adapters.client import MultiServerMCPClient

from config import BASE_DIR, env


def _connection(provider: str) -> dict:
    if provider == "tavily":
        key = env("TAVILY_API_KEY")
        if not key:
            raise ValueError("Tavily API key is not configured.")
        return {
            "transport": "streamable_http",
            "url": "https://mcp.tavily.com/mcp/?" + urlencode({"tavilyApiKey": key}),
        }
    servers = {
        "aviationstack": ("custom_aviation_mcp_server.py", "AVIATIONSTACK_API_KEY"),
        "weather": ("custom_weather_mcp_server.py", "OPENWEATHER_API_KEY"),
    }
    filename, key_name = servers[provider]
    key = env(key_name)
    if not key:
        raise ValueError(f"{key_name} is not configured.")
    return {
        "transport": "stdio",
        "command": sys.executable,
        "args": [str(BASE_DIR / filename)],
        "env": {key_name: key},
    }


async def _tools(provider: str):
    client = MultiServerMCPClient({provider: _connection(provider)})
    return await asyncio.wait_for(client.get_tools(), timeout=25)


async def _call(provider: str, tool_name: str, args: dict):
    tools = await _tools(provider)
    tool = next((tool for tool in tools if tool.name == tool_name), None)
    if tool is None:
        raise RuntimeError(f"MCP tool {tool_name} not found.")
    return await asyncio.wait_for(tool.ainvoke(args), timeout=40)


async def get_all_tools():
    """Diagnostic: each configured provider is checked independently."""
    for provider in ("tavily", "aviationstack", "weather"):
        try:
            tools = await _tools(provider)
            print(f"{provider}: {', '.join(t.name for t in tools)}")
        except Exception as exc:
            # Avoid printing raw URLs or credentials in connection errors.
            print(f"{provider}: unavailable ({type(exc).__name__})")


async def tavily_mcp_search(query: str):
    return await _call("tavily", "tavily_search", {"query": query})


async def aviation_mcp_call(tool_name: str, tool_args: dict | None = None):
    return await _call("aviationstack", tool_name, tool_args or {})


async def weather_mcp_search(city: str):
    return await _call("weather", "get_current_weather", {"city": city})


async def forecast_mcp_search(city: str):
    return await _call("weather", "get_forecast", {"city": city})
