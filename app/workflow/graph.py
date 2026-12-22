"""LangGraph multi-agent orchestration workflow for TripMate AI.

Coordinates all six specialised agents over a shared `TripState`:
    User Request
      → Travel Request Agent
      → Flight Agent
      → Hotel Agent
      → Itinerary Agent
      → Budget Agent
      → Recommendation Agent
      → Final Travel Plan (persisted via PostgreSQL / SQLite checkpoint store)
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from app.agents import (
    run_budget_agent,
    run_flight_agent,
    run_hotel_agent,
    run_itinerary_agent,
    run_recommendation_agent,
    run_travel_request_agent,
)
from app.config import get_settings
from app.database.checkpoint import get_checkpoint_store
from app.models import TripState


def _safe_node(
    name: str,
    display_name: str,
    fn: Callable[[TripState], dict[str, Any]],
) -> Callable[[TripState], dict[str, Any]]:
    """Wrap an agent node so unexpected runtime issues degrade gracefully."""

    def wrapper(state: TripState) -> dict[str, Any]:
        try:
            return fn(state)
        except Exception:
            logs = list(state.get("agent_logs") or [])
            warnings = list(state.get("warnings") or [])
            warnings.append(
                f"{display_name} encountered a temporary issue. Showing best available data."
            )
            logs.append(
                {
                    "agent_name": name,
                    "display_name": display_name,
                    "status": "warning",
                    "message": "Encountered a temporary error and continued safely.",
                    "duration_ms": 0,
                    "mode": "demo",
                }
            )
            return {"agent_logs": logs, "warnings": warnings}

    return wrapper


def _build_langgraph_workflow():
    """Compile the StateGraph using LangGraph if installed."""
    try:
        from langgraph.graph import END, START, StateGraph

        graph = StateGraph(TripState)
        graph.add_node(
            "travel_request_agent",
            _safe_node("travel_request_agent", "Travel Request Agent", run_travel_request_agent),
        )
        graph.add_node(
            "flight_agent",
            _safe_node("flight_agent", "Flight Agent", run_flight_agent),
        )
        graph.add_node(
            "hotel_agent",
            _safe_node("hotel_agent", "Hotel Agent", run_hotel_agent),
        )
        graph.add_node(
            "itinerary_agent",
            _safe_node("itinerary_agent", "Itinerary Agent", run_itinerary_agent),
        )
        graph.add_node(
            "budget_agent",
            _safe_node("budget_agent", "Budget Agent", run_budget_agent),
        )
        graph.add_node(
            "recommendation_agent",
            _safe_node("recommendation_agent", "Recommendation Agent", run_recommendation_agent),
        )

        graph.add_edge(START, "travel_request_agent")
        graph.add_edge("travel_request_agent", "flight_agent")
        graph.add_edge("flight_agent", "hotel_agent")
        graph.add_edge("hotel_agent", "itinerary_agent")
        graph.add_edge("itinerary_agent", "budget_agent")
        graph.add_edge("budget_agent", "recommendation_agent")
        graph.add_edge("recommendation_agent", END)

        store = get_checkpoint_store()
        checkpointer = store.get_langgraph_checkpointer()
        return graph.compile(checkpointer=checkpointer) if checkpointer else graph.compile()
    except ImportError:
        return None


_COMPILED_GRAPH = None


def _get_graph():
    global _COMPILED_GRAPH
    if _COMPILED_GRAPH is None:
        _COMPILED_GRAPH = _build_langgraph_workflow()
    return _COMPILED_GRAPH


def _run_sequential_fallback(initial_state: TripState) -> TripState:
    """Equivalent shared-state runner if LangGraph is not installed locally."""
    state: dict[str, Any] = dict(initial_state)
    pipeline = [
        ("travel_request_agent", "Travel Request Agent", run_travel_request_agent),
        ("flight_agent", "Flight Agent", run_flight_agent),
        ("hotel_agent", "Hotel Agent", run_hotel_agent),
        ("itinerary_agent", "Itinerary Agent", run_itinerary_agent),
        ("budget_agent", "Budget Agent", run_budget_agent),
        ("recommendation_agent", "Recommendation Agent", run_recommendation_agent),
    ]
    for name, label, fn in pipeline:
        updates = _safe_node(name, label, fn)(state)
        state.update(updates)
    return state  # type: ignore[return-value]


def execute_trip_workflow(
    raw_request: dict[str, Any],
    thread_id: Optional[str] = None,
    existing_state: Optional[dict[str, Any]] = None,
    continuation_message: str = "",
) -> dict[str, Any]:
    """Run the full multi-agent travel planning workflow and checkpoint the result."""
    settings = get_settings()
    store = get_checkpoint_store()
    now_iso = datetime.now(timezone.utc).isoformat()
    resolved_thread_id = thread_id or f"trip-{uuid.uuid4().hex[:10]}"

    revision_history = list((existing_state or {}).get("revision_history") or [])
    if continuation_message:
        revision_history.append(
            {
                "timestamp": now_iso,
                "message": continuation_message,
                "summary": "Trip plan updated across flights, hotels, itinerary, and budget.",
            }
        )

    initial_state: TripState = {
        "thread_id": resolved_thread_id,
        "created_at": (existing_state or {}).get("created_at") or now_iso,
        "updated_at": now_iso,
        "demo_mode": settings.is_demo_mode,
        "raw_request": raw_request,
        "continuation_message": continuation_message,
        "revision_history": revision_history,
        "trip_details": dict((existing_state or {}).get("trip_details") or {}),
        "flights": [],
        "hotels": [],
        "itinerary": [],
        "budget": {},
        "recommendation": {},
        "travel_tips": {},
        "agent_logs": [],
        "warnings": [],
        "service_modes": {},
    }

    compiled = _get_graph()
    if compiled is not None:
        config = {"configurable": {"thread_id": resolved_thread_id}}
        final_state = dict(compiled.invoke(initial_state, config=config))
    else:
        final_state = dict(_run_sequential_fallback(initial_state))

    # Deduplicate warnings cleanly
    deduped_warnings: list[str] = []
    for w in final_state.get("warnings") or []:
        if w and w not in deduped_warnings:
            deduped_warnings.append(w)
    final_state["warnings"] = deduped_warnings

    # Reflect demo_mode accurately based on what actually ran
    modes = final_state.get("service_modes") or {}
    final_state["demo_mode"] = any(
        modes.get(k) == "demo"
        for k in ("travel_agent", "flight_agent", "hotel_agent", "itinerary_agent")
    )

    final_state["updated_at"] = datetime.now(timezone.utc).isoformat()
    store.save_session(final_state)
    return final_state


def seed_sample_trip_if_empty() -> None:
    """Create the flagship Hyderabad -> Goa sample trip when storage is empty."""
    store = get_checkpoint_store()
    if store.list_sessions(limit=1):
        return
    execute_trip_workflow(
        raw_request={
            "natural_language_query": (
                "Plan a 5-day trip from Hyderabad to Goa for 2 people with a budget of "
                "₹50,000. I like beaches, adventure activities and local food."
            ),
            "origin": "Hyderabad",
            "destination": "Goa",
            "travelers": 2,
            "budget": 50000,
            "travel_style": "Adventure",
            "interests": ["Beaches", "Adventure", "Local Food"],
        },
        thread_id="demo-hyd-goa-01",
    )
