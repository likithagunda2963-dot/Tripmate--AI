"""Agent 6: Recommendation Agent.

Synthesizes outputs from all previous agents into a cohesive final travel
recommendation, travel tips, and practical money-saving advice.
"""

from __future__ import annotations

import time
from typing import Any

from app.models import TripState
from app.services.demo_data import get_demo_travel_tips
from app.services.llm import GroqLLMService

RECOMMENDATION_SYSTEM_PROMPT = """You are the Recommendation Agent for TripMate AI.
Combine the provided flight, hotel, itinerary, and budget details into a crisp, encouraging executive recommendation.
Return ONLY valid JSON with these keys:
{
  "headline": "Memorable 6-10 word trip headline",
  "summary": "2-3 clear sentences explaining why this plan is ideal",
  "why_this_works": ["reason 1", "reason 2", "reason 3"],
  "money_saving_tips": ["tip 1", "tip 2", "tip 3"],
  "weather_note": "1 practical weather sentence"
}"""


def run_recommendation_agent(state: TripState) -> dict[str, Any]:
    """Generate final travel recommendation and curated travel tips."""
    started = time.perf_counter()
    details = state.get("trip_details") or {}
    flights = state.get("flights") or []
    hotels = state.get("hotels") or []
    itinerary = state.get("itinerary") or []
    budget = state.get("budget") or {}
    warnings = list(state.get("warnings") or [])
    logs = list(state.get("agent_logs") or [])
    service_modes = dict(state.get("service_modes") or {})

    destination = details.get("destination", "Goa")
    origin = details.get("origin", "Hyderabad")
    duration_days = int(details.get("duration_days", 5))
    travelers = int(details.get("travelers", 2))
    travel_style = details.get("travel_style", "Standard")
    interests = details.get("interests") or ["Sightseeing", "Local Food"]

    best_flight = next((f for f in flights if f.get("recommended")), flights[0] if flights else {})
    best_hotel = next((h for h in hotels if h.get("recommended")), hotels[0] if hotels else {})
    top_activities = [
        act.get("title", "")
        for day in itinerary[:5]
        for act in day.get("activities", [])[:1]
        if act.get("title")
    ][:5]

    best_flight_str = (
        f"{best_flight.get('airline')} {best_flight.get('flight_number')} "
        f"({best_flight.get('departure_time')} → {best_flight.get('arrival_time')}, "
        f"₹{int(best_flight.get('price_per_person', 0)):,}/person)"
        if best_flight
        else "Flexible flight option"
    )
    best_hotel_str = (
        f"{best_hotel.get('name')} ({best_hotel.get('category')}, "
        f"₹{int(best_hotel.get('price_per_night', 0)):,}/night, ★ {best_hotel.get('rating')})"
        if best_hotel
        else "Recommended central stay"
    )

    llm = GroqLLMService()
    mode = "demo"
    rec_extra: dict[str, Any] = {}

    if llm.is_available:
        user_prompt = (
            f"Trip: {duration_days}-day {travel_style} trip from {origin} to {destination} for {travelers} travellers.\n"
            f"Interests: {', '.join(interests)}\n"
            f"Best Flight: {best_flight_str}\n"
            f"Best Hotel: {best_hotel_str}\n"
            f"Estimated Total: INR {int(budget.get('total_estimated', 0))} vs User Budget: INR {int(budget.get('user_budget', 0))} ({budget.get('status')}).\n"
            f"Highlight activities: {', '.join(top_activities)}"
        )
        parsed, err = llm.invoke_json(RECOMMENDATION_SYSTEM_PROMPT, user_prompt, temperature=0.35)
        if parsed:
            rec_extra = parsed
            mode = "live"
        elif err:
            warnings.append(err)

    budget_status = budget.get("status", "Within Budget")
    diff = int(abs(float(budget.get("difference", 0))))
    default_summary = (
        f"Based on your preferences for {', '.join(interests[:3]).lower()} and your "
        f"₹{int(budget.get('user_budget', 50000)):,} budget, this {duration_days}-day {destination} itinerary "
        f"delivers the strongest balance between sightseeing, adventure, authentic local food, and comfort. "
        + (
            f"At an estimated ₹{int(budget.get('total_estimated', 0)):,}, it keeps you comfortably within budget with ₹{diff:,} to spare."
            if budget_status == "Within Budget"
            else f"At an estimated ₹{int(budget.get('total_estimated', 0)):,}, it is {budget_status.lower()} by ₹{diff:,}, with easy swap options included."
        )
    )

    recommendation = {
        "headline": str(
            rec_extra.get("headline")
            or f"Curated {duration_days}-Day {destination} Escape Built Around You"
        ),
        "summary": str(rec_extra.get("summary") or default_summary),
        "best_flight": best_flight_str,
        "best_hotel": best_hotel_str,
        "top_activities": top_activities,
        "why_this_works": list(
            rec_extra.get("why_this_works")
            or [
                f"Early efficient flight timing maximizes your active time on Day 1 in {destination}.",
                f"Recommended stay ({best_hotel.get('name', 'top pick')}) sits close to key spots, reducing daily cab costs.",
                "Every itinerary day includes weather-backup alternatives and authentic local food pairings.",
            ]
        )[:4],
        "money_saving_tips": list(
            rec_extra.get("money_saving_tips")
            or [
                "Book round-trip flights 3–4 weeks ahead and avoid late-evening return surges.",
                "Bundle water sports or sightseeing tickets as a single combo for 15–20% savings.",
                "Swap one sit-down tourist meal per day for a popular local thali or street-food gem.",
            ]
        )[:4],
        "weather_note": str(
            rec_extra.get("weather_note")
            or f"Pack light breathable layers and sunscreen; indoor alternatives are built into every day for sudden showers in {destination}."
        ),
    }

    travel_tips = get_demo_travel_tips(destination)
    service_modes["recommendation_agent"] = mode
    elapsed = int((time.perf_counter() - started) * 1000)

    logs.append(
        {
            "agent_name": "recommendation_agent",
            "display_name": "Recommendation Agent",
            "status": "completed",
            "message": f"Synthesised final recommendation & practical tips for {destination}.",
            "duration_ms": max(12, elapsed),
            "mode": mode,
        }
    )

    return {
        "recommendation": recommendation,
        "travel_tips": travel_tips,
        "warnings": warnings,
        "agent_logs": logs,
        "service_modes": service_modes,
    }
