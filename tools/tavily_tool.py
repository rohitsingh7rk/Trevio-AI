"""Optional direct Tavily fallback if remote MCP is unavailable."""
from tavily import TavilyClient
from config import env


def tavily_search(query: str) -> str:
    key = env("TAVILY_API_KEY")
    if not key:
        return "Hotel research unavailable: Tavily API key is not configured."
    try:
        response = TavilyClient(api_key=key).search(query=query, max_results=5)
        results = [
            f"{i}. {r.get('title', 'Unknown')}\n{r.get('url', '')}\n{r.get('content', '')[:500]}"
            for i, r in enumerate(response.get("results", []), 1)
        ]
        return "\n\n".join(results) or "No hotel research results returned."
    except Exception:
        return "Hotel research unavailable: Tavily request failed."
