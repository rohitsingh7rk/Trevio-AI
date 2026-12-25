"""Offline regression tests: no API keys, database, or paid calls required."""
import os
import unittest
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langchain_mcp_adapters.client import MultiServerMCPClient

from app import app
from backend import TripDetails, TravelService, build_graph
from config import BASE_DIR
from custom_weather_mcp_server import get_current_weather, get_forecast
from tools.flight_tool import format_flight, parse_route, resolve_location_to_iata, search_flights


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"TREVIO_MODE": "demo", "DATABASE_URL": ""})
        self.env.start()
        self.client = TestClient(app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()

    def test_home_static_health(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("Demo mode", home.text)
        self.assertEqual(self.client.get("/static/script.js").status_code, 200)
        self.assertEqual(self.client.get("/health").json()["mode"], "demo")

    def test_end_to_end_demo_and_followup(self):
        response = self.client.post("/api/travel", json={"message": "Plan a trip to Tokyo"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertIn("Offline demonstration", data["answer"])
        self.assertIn("weather_results", data)
        self.assertEqual(data["llm_calls"], 0)
        second = self.client.post("/api/travel", json={"message": "Make it 5 days", "thread_id": data["thread_id"]})
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["thread_id"], data["thread_id"])
        third = self.client.post("/api/travel", json={"message": "Another trip"})
        self.assertNotEqual(third.json()["thread_id"], data["thread_id"])

    def test_validation(self):
        self.assertEqual(self.client.post("/api/travel", json={"message": "   "}).status_code, 400)
        self.assertEqual(self.client.post("/api/travel", json={"message": "a" * 5001}).status_code, 422)
        self.assertEqual(self.client.post("/api/travel", json={"message": "Trip", "thread_id": "../bad"}).status_code, 422)

    def test_sanitized_backend_error(self):
        with patch.object(app.state.travel_service, "run", new=AsyncMock(side_effect=ValueError("secret-key"))):
            result = self.client.post("/api/travel", json={"message": "Trip"})
        self.assertEqual(result.status_code, 502)
        self.assertNotIn("secret-key", result.text)


class ToolTests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(parse_route("Flights from Delhi to Tokyo"), ("DEL", "NRT"))
        self.assertEqual(parse_route("Flights to New Delhi from London"), ("LHR", "DEL"))
        self.assertEqual(parse_route("Plan a 7 days Japan trip from Delhi under 2 lakhs"), ("DEL", "NRT"))
        self.assertEqual(resolve_location_to_iata("Mumbai, India"), "BOM")
        self.assertIsNone(resolve_location_to_iata("SomeNonexistentCity"))
        self.assertEqual(parse_route("all country flight info"), (None, None))

    def test_nullable_flight_fields(self):
        self.assertIn("Unknown airline", format_flight({"airline": None, "flight": None, "departure": None}))

    @patch.dict(os.environ, {"AVIATIONSTACK_API_KEY": "test-key"})
    @patch("tools.flight_tool.requests.get")
    def test_flights_filtered_and_safe_error(self, request):
        request.return_value = Mock(status_code=200, json=lambda: {"data": [{"airline": {"name": "Sample Airline"}}]})
        result = search_flights("Flights from Delhi to Tokyo")
        self.assertIn("Sample Airline", result)
        self.assertIn("no fares", result)
        self.assertEqual(request.call_args.kwargs["params"]["dep_iata"], "DEL")
        self.assertEqual(request.call_args.kwargs["params"]["arr_iata"], "NRT")
        request.reset_mock()
        self.assertIn("Could not resolve", search_flights("Flights from Nowhere to Tokyo"))
        request.assert_not_called()

    @patch.dict(os.environ, {"OPENWEATHER_API_KEY": "test-key"})
    @patch("custom_weather_mcp_server.requests.get")
    def test_weather_http_error(self, request):
        request.return_value = Mock(status_code=401, json=lambda: {"message": "invalid"})
        self.assertIn("error", get_forecast("Delhi"))
        self.assertIn("error", get_current_weather("Delhi"))
        self.assertEqual(request.call_args.kwargs["timeout"], 15)

    @patch.dict(os.environ, {"OPENWEATHER_API_KEY": "test-key"})
    @patch("custom_weather_mcp_server.requests.get")
    def test_forecast_valid_payload(self, request):
        request.return_value = Mock(status_code=200, json=lambda: {"list": [
            {"dt_txt": "2026-12-25 12:00:00", "main": {"temp": 15}, "weather": [{"description": "clear"}]}
        ]})
        self.assertEqual(get_forecast("Delhi")["forecast"][0]["temperature_c"], 15)


class AsyncGraphTests(unittest.IsolatedAsyncioTestCase):
    @patch.dict(os.environ, {"AVIATIONSTACK_API_KEY": "test", "OPENWEATHER_API_KEY": "test", "TAVILY_API_KEY": "test"})
    async def test_live_graph_with_mocked_model_and_services(self):
        llm = Mock()
        llm.with_structured_output.return_value.ainvoke = AsyncMock(return_value=TripDetails(
            origin="Delhi", destination="Tokyo", trip_context="Tokyo trip"
        ))
        llm.ainvoke = AsyncMock(side_effect=[AIMessage(content="Mock itinerary"), AIMessage(content="Mock final response")])
        service = TravelService(build_graph(InMemorySaver(), False, llm), False, "memory")
        with patch("backend.aviation_mcp_call", new=AsyncMock(side_effect=RuntimeError("secret"))), \
             patch("backend.tavily_mcp_search", new=AsyncMock(return_value="Sample hotel")), \
             patch("backend.weather_mcp_search", new=AsyncMock(return_value="Sample weather")), \
             patch("backend.forecast_mcp_search", new=AsyncMock(side_effect=RuntimeError("secret"))):
            result = await service.run("Trip to Tokyo")
        self.assertEqual(result["answer"], "Mock final response")
        self.assertEqual(result["llm_calls"], 3)
        self.assertIn("lookup failed", result["flight_results"])
        self.assertIn("Sample hotel", result["hotel_results"])
        self.assertIn("unavailable", result["weather_results"])
        self.assertNotIn("secret", str(result))

    async def test_local_mcp_servers(self):
        import sys
        client = MultiServerMCPClient({
            "weather": {"transport": "stdio", "command": sys.executable, "args": [str(BASE_DIR / "custom_weather_mcp_server.py")], "env": {"OPENWEATHER_API_KEY": ""}},
            "aviation": {"transport": "stdio", "command": sys.executable, "args": [str(BASE_DIR / "custom_aviation_mcp_server.py")], "env": {"AVIATIONSTACK_API_KEY": ""}},
        })
        tools = {tool.name: tool for tool in await client.get_tools()}
        self.assertIn("get_current_weather", tools)
        self.assertIn("get_forecast", tools)
        self.assertIn("search_flights", tools)
        result = await tools["get_current_weather"].ainvoke({"city": "Delhi"})
        self.assertIn("not configured", str(result))
        result = await tools["search_flights"].ainvoke({"query": "Flights from Delhi to Tokyo"})
        self.assertIn("missing", str(result))


if __name__ == "__main__":
    unittest.main()
