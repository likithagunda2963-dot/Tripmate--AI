"""Agent 5: Budget Agent.

Computes a transparent breakdown across Flights, Accommodation, Food,
Local Transportation, Activities, and Miscellaneous expenses and evaluates
fit against the user's budget.
"""

from __future__ import annotations

import time
from typing import Any

from app.models import TripState


def run_budget_agent(state: TripState) -> dict[str, Any]:
    """Calculate total estimated expenses and compare with user budget."""
    started = time.perf_counter()
    details = state.get("trip_details") or {}
    flights = state.get("flights") or []
    hotels = state.get("hotels") or []
    itinerary = state.get("itinerary") or []
    logs = list(state.get("agent_logs") or [])
    service_modes = dict(state.get("service_modes") or {})

    user_budget = max(1000.0, float(details.get("budget", 50000.0)))
    travelers = max(1, int(details.get("travelers", 2)))
    duration_days = max(1, int(details.get("duration_days", 5)))
    travel_style = details.get("travel_style", "Standard")

    # Select recommended flight & hotel
    best_flight = next((f for f in flights if f.get("recommended")), flights[0] if flights else None)
    best_hotel = next((h for h in hotels if h.get("recommended")), hotels[0] if hotels else None)

    flights_cost = float(best_flight.get("total_price", 0.0)) if best_flight else 0.0
    hotel_cost = float(best_hotel.get("total_price", 0.0)) if best_hotel else 0.0

    # Activities cost directly from itinerary (capped sensibly if LLM duplicates meal costs)
    raw_activities = sum(float(day.get("daily_estimated_cost", 0.0)) for day in itinerary)
    # Split out dining-tagged activities so food isn't double counted
    food_in_itinerary = 0.0
    non_food_activities = 0.0
    for day in itinerary:
        for act in day.get("activities", []):
            cat = str(act.get("category", "")).lower()
            cost = float(act.get("estimated_cost", 0.0))
            if "food" in cat or "dining" in cat or "cafe" in cat:
                food_in_itinerary += cost
            else:
                non_food_activities += cost

    # Per-person per-day meal benchmark adjusted by travel style
    meal_rate_map = {
        "Budget": 500,
        "Standard": 750,
        "Adventure": 700,
        "Relaxation": 900,
        "Family": 750,
        "Luxury": 1500,
    }
    daily_food_base = meal_rate_map.get(travel_style, 750) * travelers * duration_days
    food_cost = max(food_in_itinerary, round(daily_food_base * 0.9, -2))

    # Local transport (airport transfers + scooter/cab daily estimate)
    transport_rate_map = {
        "Budget": 450,
        "Standard": 700,
        "Adventure": 750,
        "Relaxation": 900,
        "Family": 1000,
        "Luxury": 1600,
    }
    local_transport = float(transport_rate_map.get(travel_style, 700) * duration_days)

    activities_cost = round(max(1200.0, non_food_activities), -2) if raw_activities else float(
        1500 * travelers
    )

    subtotal = flights_cost + hotel_cost + food_cost + local_transport + activities_cost
    misc_cost = round(subtotal * 0.055, -2)
    total_estimated = round(subtotal + misc_cost, 0)

    difference = round(user_budget - total_estimated, 0)
    pct_used = round((total_estimated / user_budget) * 100, 1)

    if total_estimated <= user_budget:
        status_label = "Within Budget"
        status_color = "emerald"
        notes = f"Great news! You have an estimated buffer of ₹{int(difference):,} remaining for souvenirs or upgrades."
    elif total_estimated <= user_budget * 1.15:
        status_label = "Slightly Over Budget"
        status_color = "amber"
        notes = (
            f"Estimated total exceeds your target by ₹{int(abs(difference)):,} ({pct_used}% of budget). "
            "Switching to the Budget hotel option or early-morning flight can bring this comfortably inside your limit."
        )
    else:
        status_label = "Significantly Over Budget"
        status_color = "rose"
        notes = (
            f"Estimated total is ₹{int(abs(difference)):,} above your budget ({pct_used}%). "
            "Consider trimming a day, selecting the Budget stay, or adjusting travel style using Continue Planning."
        )

    palette = [
        ("flights", "Flights", flights_cost, "#38bdf8", "Round-trip airfare for all travellers"),
        ("accommodation", "Hotels", hotel_cost, "#818cf8", "Stay including recommended tier"),
        ("food", "Food", food_cost, "#c084fc", "Meals, local eateries, cafes & desserts"),
        ("local_transport", "Transport", local_transport, "#2dd4bf", "Airport transfers & local rentals/cabs"),
        ("activities", "Activities", activities_cost, "#fbbf24", "Water sports, tours, entries & experiences"),
        ("miscellaneous", "Miscellaneous", misc_cost, "#fb7185", "Tips, water, snacks & contingency buffer"),
    ]

    breakdown_items = []
    for key, label, amt, color, desc in palette:
        share = round((amt / total_estimated) * 100, 1) if total_estimated > 0 else 0.0
        breakdown_items.append(
            {
                "category": key,
                "label": label,
                "amount": round(amt, 0),
                "percentage": share,
                "color": color,
                "description": desc,
            }
        )

    budget_data = {
        "flights": round(flights_cost, 0),
        "accommodation": round(hotel_cost, 0),
        "food": round(food_cost, 0),
        "local_transport": round(local_transport, 0),
        "activities": round(activities_cost, 0),
        "miscellaneous": round(misc_cost, 0),
        "total_estimated": total_estimated,
        "user_budget": round(user_budget, 0),
        "difference": difference,
        "status": status_label,
        "status_color": status_color,
        "percentage_used": pct_used,
        "per_person_cost": round(total_estimated / travelers, 0),
        "breakdown_items": breakdown_items,
        "notes": notes,
    }

    service_modes["budget_agent"] = "live"
    elapsed = int((time.perf_counter() - started) * 1000)
    logs.append(
        {
            "agent_name": "budget_agent",
            "display_name": "Budget Agent",
            "status": "completed",
            "message": (
                f"Estimated total: ₹{int(total_estimated):,} vs budget ₹{int(user_budget):,} "
                f"({status_label}, ₹{int(total_estimated / travelers):,}/person)."
            ),
            "duration_ms": max(10, elapsed),
            "mode": "live",
        }
    )

    return {
        "budget": budget_data,
        "agent_logs": logs,
        "service_modes": service_modes,
    }
