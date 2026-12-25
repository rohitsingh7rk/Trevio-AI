"""Local OpenWeather MCP service."""
import requests
from mcp.server.fastmcp import FastMCP
from config import env

mcp = FastMCP("Weather MCP Server")


def _request(endpoint: str, city: str) -> dict:
    key = env("OPENWEATHER_API_KEY")
    if not key:
        return {"error": "OPENWEATHER_API_KEY is not configured."}
    if not city.strip():
        return {"error": "A city is required."}
    try:
        response = requests.get(
            f"https://api.openweathermap.org/data/2.5/{endpoint}",
            params={"q": city, "appid": key, "units": "metric"},
            timeout=15,
        )
        data = response.json()
        if response.status_code != 200:
            return {"error": f"OpenWeather returned HTTP {response.status_code}."}
        if not isinstance(data, dict):
            return {"error": "Unexpected OpenWeather response."}
        return data
    except (requests.RequestException, ValueError):
        return {"error": "OpenWeather request failed or returned invalid data."}


@mcp.tool()
def get_current_weather(city: str) -> dict:
    """Get current conditions for a city, metric units."""
    data = _request("weather", city)
    if "error" in data:
        return data
    try:
        return {
            "city": data["name"],
            "temperature_c": data["main"]["temp"],
            "feels_like_c": data["main"]["feels_like"],
            "humidity": data["main"]["humidity"],
            "condition": data["weather"][0]["description"],
            "wind_speed_m_s": data["wind"]["speed"],
        }
    except (KeyError, IndexError, TypeError):
        return {"error": "Incomplete weather data."}


@mcp.tool()
def get_forecast(city: str) -> dict:
    """Get up to five days of 3-hour forecasts (times in UTC)."""
    data = _request("forecast", city)
    if "error" in data:
        return data
    try:
        return {
            "city": city,
            "timezone": "UTC",
            "forecast": [
                {
                    "datetime": item["dt_txt"],
                    "temperature_c": item["main"]["temp"],
                    "weather": item["weather"][0]["description"],
                }
                for item in data["list"][:40]
            ],
        }
    except (KeyError, IndexError, TypeError):
        return {"error": "Incomplete forecast data."}


if __name__ == "__main__":
    mcp.run(transport="stdio")
