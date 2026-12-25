"""FastAPI entry point. Start with: python app.py"""
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from backend import create_service
from config import BASE_DIR

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with create_service() as service:
        app.state.travel_service = service
        yield


app = FastAPI(title="Trevio AI", description="Multi-agent travel planner", version="1.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class TravelRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    thread_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,128}$")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    service = request.app.state.travel_service
    return templates.TemplateResponse(
        request=request, name="index.html",
        context={"demo_mode": service.demo},
    )


@app.post("/api/travel")
async def travel_planner(request_data: TravelRequest, request: Request):
    user_message = request_data.message.strip()
    if not user_message:
        return JSONResponse(status_code=400, content={"success": False, "error": "Message cannot be empty."})
    try:
        result = await request.app.state.travel_service.run(user_message, request_data.thread_id)
        return {"success": True, **result}
    except Exception as exc:
        # Provider errors can contain secret-bearing URLs or headers.
        logger.error("Travel workflow failed (%s)", type(exc).__name__)
        return JSONResponse(status_code=502, content={
            "success": False,
            "error": "The travel workflow could not finish. Check API credentials, model availability and provider connectivity, then retry.",
        })


@app.get("/health")
async def health_check(request: Request):
    service = request.app.state.travel_service
    return {"status": "ok", "mode": "demo" if service.demo else "live", "persistence": service.persistence}


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return Response(status_code=204)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
