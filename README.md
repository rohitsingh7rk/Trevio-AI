# Trevio — Multi-Agent AI Travel Planner

Trevio turns a natural-language travel request into a structured plan. It uses a five-node asynchronous LangGraph workflow, FastAPI, Groq, and MCP-based travel research.

## Quick start (Windows PowerShell)

Install Python 3.11 or 3.12, extract this ZIP, and open a terminal in the folder containing `app.py`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

If your PowerShell execution policy blocks activation, you can instead run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and `.\.venv\Scripts\python.exe app.py` directly.

For macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
python app.py
```

Open **http://127.0.0.1:8000/**. The API documentation is available at **http://127.0.0.1:8000/docs**.

By default the app starts in **demo mode** if no Groq key is configured. It runs the complete graph with explicitly labeled offline sample guidance, without using paid APIs or inventing real flight, hotel, or weather data.

## Enable live AI planning

Edit `.env` (never commit it), add your actual credentials, and restart the app.

```dotenv
TREVIO_MODE=auto
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-120b
TAVILY_API_KEY=
AVIATIONSTACK_API_KEY=
OPENWEATHER_API_KEY=
DEFAULT_ORIGIN_IATA=DEL
DATABASE_URL=
```

- Groq is required for live AI generation. Choose a model available to your Groq account that supports structured output.
- Tavily, AviationStack, and OpenWeather are optional. Missing or failed providers are reported as unavailable, not fabricated.
- AviationStack supplies recent flight-status records, not future ticket prices or confirmed booking availability.
- OpenWeather forecast data covers up to five days; dates farther out need a later forecast.
- `DEFAULT_ORIGIN_IATA` is configurable; Delhi (DEL) is the example default when only a destination is given.
- Set `TREVIO_MODE=demo` to force offline mode; `live` requires a Groq key and `auto` selects based on whether the key is configured.

### Checkpoint persistence

Without `DATABASE_URL`, LangGraph uses an in-memory checkpointer. Conversation IDs persist in the current browser tab and state is kept until the server stops.

To keep state across server restarts, create a PostgreSQL database and set its connection URI, e.g.:

```dotenv
DATABASE_URL=postgresql://user:password@localhost:5432/travel_db
```

The async checkpointer initializes its schema at application startup. The database user needs permission to create and modify the checkpoint tables. For hosted PostgreSQL, copy the provider's connection URI with its required SSL settings. If the configured database connection fails, startup fails rather than silently losing persistence.

## Workflow

```
START → Flight Agent → Hotel Agent → Weather Agent
      → Itinerary Agent → Final Agent → END
```

1. **Flight agent:** extracts the latest trip context with Groq structured output, resolves airports and calls the local AviationStack MCP server with a route filter.
2. **Hotel agent:** searches via the [Tavily MCP integration](https://mcp.tavily.com/mcp/) with a direct Tavily API fallback.
3. **Weather agent:** calls the custom local weather MCP server for current conditions and a forecast.
4. **Itinerary agent:** combines available research with the request and budget.
5. **Final agent:** formats a readable, qualified Markdown travel plan.

The MCP servers are isolated per provider. Both local servers use the current Python executable and stdio, so `uvx` or a downloaded third-party AviationStack server is no longer needed. The remote Tavily server uses streamable HTTP. The browser renders sanitized Markdown (plain-text fallback when CDN libraries are unavailable).

## Project structure

```
app.py                         FastAPI entry point and lifespan
backend.py                     Async LangGraph graph and checkpoint service
config.py                      Environment configuration
mcp_client.py                  Provider-isolated MCP client
custom_aviation_mcp_server.py  Local flight-status MCP server
custom_weather_mcp_server.py   Local weather MCP server
tools/flight_tool.py           Route parsing and AviationStack HTTP integration
tools/tavily_tool.py           Direct Tavily fallback
static/                        CSS and JavaScript
templates/                     Web page
tests/test_travel.py           Offline regression tests
test.py                        Manual MCP discovery
mcp_client_test.py             Manual Tavily smoke test
excalidraw_files/              Original architecture/design assets
.env.example                   Safe configuration template
Dockerfile                     Optional container deployment
```

## API

- `GET /` — Web UI
- `GET /health` — Server status, current mode and persistence type (not a readiness check for external services)
- `POST /api/travel` — Generate a plan; provide an optional previous `thread_id` to continue the conversation.

Example JSON body:

```json
{"message": "Plan a 3-day trip from Delhi to Tokyo"}
```

The response includes the final answer, individual agent results, thread ID, mode and number of actual model calls made by the workflow (excluding internal SDK retries). The request limit is 5,000 characters.
## Application Screenshots

### Homepage
![Homepage](./images/ph1.png)

### Travel Plan Results
![Result 1](./images/ph2.png)

![Result 2](./images/ph3.png)

![Result 3](./images/ph4.png)

![Result 4](./images/ph5.png)

![Result 5](./images/ph6.png)
## Run tests

```bash
python -m unittest discover -s tests -v
python -m compileall -q .
```

The tests exercise the demo API, thread behavior, validation, route filters, weather errors, simulated live-mode workflow, and actual local MCP tool discovery and calls with no credentials. To check configured MCP services manually:

```bash
python test.py
```

## Docker (optional)

```bash
docker build -t trevio .
docker run --rm -p 8000:8000 --env-file .env trevio
```

If no .env is needed, omit the --env-file option. Docker does not include a PostgreSQL server; configure an external database URL if required.

## Limitations and deployment

This is a local-development/portfolio application, not a production booking engine. It does not make bookings, authenticate users, authorize access to shared thread IDs, or impose global rate limits. Add authentication, session authorization, quotas, secure secrets management and appropriate data retention before exposing it publicly. In-memory checkpoints are lost on restart. PDF download uses a browser library with a print-to-PDF fallback if the library is unavailable.

## License

See LICENSE.
