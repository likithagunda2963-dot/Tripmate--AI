"""TripMate AI — FastAPI Application Entrypoint.

Serves both the REST API endpoints and responsive Jinja2 web templates.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

logger = logging.getLogger("tripmate")

from app import __version__
from app.config import get_settings
from app.database.checkpoint import get_checkpoint_store
from app.schemas import (
    ContinueTripRequest,
    HealthResponse,
    SavedTripSummary,
    TripPlanRequest,
    TripPlanResponse,
)
from app.workflow.graph import execute_trip_workflow, seed_sample_trip_if_empty

APP_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize persistence and seed the flagship sample trip on first boot."""
    get_checkpoint_store()
    try:
        seed_sample_trip_if_empty()
    except Exception:
        pass
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description=(
        "Intelligent multi-agent AI travel planner powered by LangGraph, LangChain, "
        "Groq LLM, AviationStack, Tavily, and PostgreSQL checkpointing."
    ),
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _inr(value: Any) -> str:
    """Format numbers in Indian numbering style: 50000 -> 50,000."""
    try:
        n = int(round(float(value)))
    except Exception:
        return "0"
    neg = n < 0
    s = str(abs(n))
    if len(s) <= 3:
        res = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        res = ",".join(groups) + "," + last3
    return f"-{res}" if neg else res


templates.env.filters["inr"] = _inr


def _base_context(request: Request, active_page: str) -> dict[str, Any]:
    s = get_settings()
    store = get_checkpoint_store()
    services = s.safe_service_status()
    services["database"]["mode"] = store.mode
    return {
        "request": request,
        "app_name": s.app_name,
        "version": __version__,
        "active_page": active_page,
        "demo_mode": s.is_demo_mode,
        "services": services,
    }


@app.exception_handler(Exception)
async def friendly_server_error_handler(request: Request, exc: Exception):
    """Log unexpected errors server-side and show a helpful UI/JSON error instead of raw 500 text."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    message = (
        "Something went wrong while processing your trip request. "
        "Please try again or check the server terminal logs for details."
    )
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            status_code=500,
            content={"error": "Server Error", "message": message},
        )
    store = get_checkpoint_store()
    ctx = _base_context(request, "trips")
    ctx["error_message"] = message
    return templates.TemplateResponse(
        request=request,
        name="trips.html",
        context={**ctx, "trips": store.list_sessions(limit=50)},
        status_code=500,
    )


@app.exception_handler(RequestValidationError)
async def friendly_validation_handler(request: Request, exc: RequestValidationError):
    """Return clean, user-friendly validation errors without stack traces."""
    messages = []
    for err in exc.errors():
        msg = err.get("msg", "Invalid input.")
        if msg.startswith("Value error, "):
            msg = msg.replace("Value error, ", "", 1)
        messages.append(msg)
    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation Error",
            "message": messages[0] if messages else "Please check your travel details and try again.",
            "details": messages,
        },
    )


# ---------------------------------------------------------------------------
# Web Page Routes (Jinja2)
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def landing_page(request: Request):
    ctx = _base_context(request, "home")
    return templates.TemplateResponse(request=request, name="index.html", context=ctx)


@app.get("/planner", response_class=HTMLResponse, include_in_schema=False)
async def planner_page(request: Request):
    ctx = _base_context(request, "planner")
    return templates.TemplateResponse(request=request, name="planner.html", context=ctx)


@app.get("/results/{thread_id}", response_class=HTMLResponse, include_in_schema=False)
async def results_page(request: Request, thread_id: str):
    store = get_checkpoint_store()
    state = store.get_session(thread_id)
    if not state:
        ctx = _base_context(request, "trips")
        ctx["error_message"] = "We couldn't find that travel plan session. It may have been deleted."
        return templates.TemplateResponse(
            request=request,
            name="trips.html",
            context={**ctx, "trips": store.list_sessions()},
            status_code=404,
        )
    ctx = _base_context(request, "results")
    ctx["trip"] = state
    return templates.TemplateResponse(request=request, name="results.html", context=ctx)


@app.get("/trips", response_class=HTMLResponse, include_in_schema=False)
async def trips_page(request: Request):
    store = get_checkpoint_store()
    ctx = _base_context(request, "trips")
    ctx["trips"] = store.list_sessions(limit=50)
    return templates.TemplateResponse(request=request, name="trips.html", context=ctx)


@app.get("/architecture", response_class=HTMLResponse, include_in_schema=False)
async def architecture_page(request: Request):
    ctx = _base_context(request, "architecture")
    return templates.TemplateResponse(request=request, name="architecture.html", context=ctx)


# ---------------------------------------------------------------------------
# REST API Routes
# ---------------------------------------------------------------------------

@app.get("/api/health", response_model=HealthResponse, tags=["System"])
async def api_health():
    s = get_settings()
    store = get_checkpoint_store()
    services = s.safe_service_status()
    services["database"]["mode"] = store.mode
    return {
        "status": "healthy",
        "app_name": s.app_name,
        "version": __version__,
        "demo_mode": s.is_demo_mode,
        "services": services,
    }


@app.post("/api/plan-trip", response_model=TripPlanResponse, tags=["Trips"])
async def api_plan_trip(payload: TripPlanRequest):
    try:
        state = execute_trip_workflow(raw_request=payload.model_dump())
        return state
    except Exception:
        logger.exception("Failed to execute /api/plan-trip workflow")
        raise HTTPException(
            status_code=500,
            detail="Unable to generate your travel plan right now. Please try again in a moment.",
        )


@app.get("/api/trips", response_model=list[SavedTripSummary], tags=["Trips"])
async def api_list_trips():
    store = get_checkpoint_store()
    return store.list_sessions(limit=50)


@app.get("/api/trip/{thread_id}", response_model=TripPlanResponse, tags=["Trips"])
async def api_get_trip(thread_id: str):
    store = get_checkpoint_store()
    state = store.get_session(thread_id)
    if not state:
        raise HTTPException(
            status_code=404,
            detail=f"Trip session '{thread_id}' was not found.",
        )
    return state


@app.post("/api/trip/{thread_id}/continue", response_model=TripPlanResponse, tags=["Trips"])
async def api_continue_trip(thread_id: str, payload: ContinueTripRequest):
    store = get_checkpoint_store()
    existing = store.get_session(thread_id)
    if not existing:
        raise HTTPException(
            status_code=404,
            detail=f"Trip session '{thread_id}' was not found.",
        )

    overrides: dict[str, Any] = {}
    if payload.budget is not None:
        overrides["budget"] = payload.budget
    if payload.travel_style is not None:
        overrides["travel_style"] = payload.travel_style
    if payload.travelers is not None:
        overrides["travelers"] = payload.travelers

    try:
        updated = execute_trip_workflow(
            raw_request=overrides,
            thread_id=thread_id,
            existing_state=existing,
            continuation_message=payload.message,
        )
        return updated
    except Exception:
        logger.exception("Failed to execute /api/trip/%s/continue workflow", thread_id)
        raise HTTPException(
            status_code=500,
            detail="Unable to update your trip right now. Please try again.",
        )


@app.delete("/api/trip/{thread_id}", tags=["Trips"])
async def api_delete_trip(thread_id: str):
    store = get_checkpoint_store()
    deleted = store.delete_session(thread_id)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail=f"Trip session '{thread_id}' was not found.",
        )
    return {"deleted": True, "thread_id": thread_id}
