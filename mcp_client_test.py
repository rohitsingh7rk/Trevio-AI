"""Manual Tavily MCP smoke test (requires TAVILY_API_KEY)."""
import asyncio
from mcp_client import tavily_mcp_search


async def main():
    print(await tavily_mcp_search("Hotels in Tokyo near public transport"))


if __name__ == "__main__":
    asyncio.run(main())
