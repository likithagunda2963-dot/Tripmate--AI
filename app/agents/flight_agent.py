"""Agent 2: Flight Agent.

Queries AviationStack for flight schedules and falls back cleanly to realistic
route-specific flight options when live flight data is unavailable.
"""

from __future__ import annotations

import time
from typing import Any

from app.models import TripState
from app.services.aviationstack import AviationStackService
from app.services.demo_data import get_demo_flights


def run_flight_agent(state: TripState) -> dict[str, Any]:
    """Retrieve, compare, and recommend flight options."""
    started = time.perf_counter()
    details = state.get("trip_details") or {}
    warnings = list(state.get("warnings") or [])
    logs = list(state.get("agent_logs") or [])
    service_modes = dict(state.get("service_modes") or {})

    origin = details.get("origin", "Hyderabad")
    origin_code = details.get("origin_code", "HYD")
    destination = details.get("destination", "Goa")
    destination_code = details.get("destination_code", "GOI")
    travelers = int(details.get("travelers", 2))
    travel_style = details.get("travel_style", "Standard")
    budget = float(details.get("budget", 50000.0))

    service = AviationStackService()
    flights, warning = service.search_flights(
        origin_code=origin_code,
        destination_code=destination_code,
        travelers=travelers,
        base_price_hint=max(5600.0, min(9200.0, (budget * 0.25) / max(1, travelers))),
    )

    mode = "live"
    status = "completed"
    if not flights:
        mode = "demo"
        status = "fallback" if service.is_available else "completed"
        if warning:
            warnings.append(warning)
        flights = get_demo_flights(
            origin=origin,
            origin_code=origin_code,
            destination=destination,
            destination_code=destination_code,
            travelers=travelers,
            travel_style=travel_style,
            budget=budget,
        )

    service_modes["flight_agent"] = mode
    best = next((f for f in flights if f.get("recommended")), flights[0])
    elapsed = int((time.perf_counter() - started) * 1000)

    logs.append(
        {
            "agent_name": "flight_agent",
            "display_name": "Flight Agent",
            "status": status,
            "message": (
                f"Compared {len(flights)} {origin_code} → {destination_code} flight options. "
                f"Best pick: {best['airline']} ({best['flight_number']}) at ₹{int(best['price_per_person']):,}/person "
                f"[{'Live' if mode == 'live' else 'Demo Data'}]."
            ),
            "duration_ms": max(15, elapsed),
            "mode": mode,
        }
    )

    return {
        "flights": flights,
        "warnings": warnings,
        "agent_logs": logs,
        "service_modes": service_modes,
    }
