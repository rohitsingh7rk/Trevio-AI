"""Local AviationStack MCP service: route-filtered flight status, not fares."""
from mcp.server.fastmcp import FastMCP
from tools.flight_tool import search_flights as lookup_flights

mcp = FastMCP("AviationStack MCP Server")


@mcp.tool()
def search_flights(query: str, limit: int = 5) -> str:
    """Find recent flight status records for a route, not booking availability."""
    return lookup_flights(query, limit)


if __name__ == "__main__":
    mcp.run(transport="stdio")
