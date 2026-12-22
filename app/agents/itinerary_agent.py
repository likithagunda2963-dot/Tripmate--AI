"""Agent 4: Itinerary Agent.

Uses Groq LLM via LangChain to generate a personalised day-by-day Morning,
Afternoon, and Evening itinerary with weather backups, food recs, and costs.
"""

from __future__ import annotations

import time
from datetime import date, timedelta
from typing import Any

from app.models import TripState
from app.services.demo_data import get_demo_itinerary
from app.services.llm import GroqLLMService
from app.services.tavily import TavilySearchService

ITINERARY_SYSTEM_PROMPT = """You are the Itinerary Agent for TripMate AI, an expert local travel planner.
Generate a realistic, well-paced day-by-day itinerary organised into Morning, Afternoon, and Evening.
Consider travel dates, budget in INR, traveller count, interests, travel time between spots, local food, and weather-independent backups.
Return ONLY valid JSON with this exact structure:
{
  "itinerary": [
    {
      "day_number": 1,
      "theme": "Concise day theme",
      "summary": "One sentence summary of the day",
      "transport_tip": "Practical local getting-around tip",
      "activities": [
        {
          "time_of_day": "Morning",
          "time_range": "09:00 AM – 12:00 PM",
          "title": "Specific activity title",
          "description": "1-2 vivid, practical sentences",
          "location": "Specific neighbourhood or landmark",
          "duration": "3 hrs",
          "estimated_cost": 700,
          "category": "Beaches | Adventure | Culture | Local Food | Sightseeing | Relaxation | Shopping | Travel",
          "weather_backup": "Indoor or weather-independent alternative",
          "food_recommendation": "Specific local dish & restaurant/cafe"
        }
      ]
    }
  ]
}
Every day MUST have 3 activities: Morning, Afternoon, and Evening.
Keep estimated_cost realistic TOTAL for the group in INR (no currency symbols, plain number)."""


def _safe_date(start_date: str, offset: int) -> str:
    try:
        return (date.fromisoformat(start_date) + timedelta(days=offset)).isoformat()
    except Exception:
        return start_date


def run_itinerary_agent(state: TripState) -> dict[str, Any]:
    """Generate a personalised day-by-day itinerary."""
    started = time.perf_counter()
    details = state.get("trip_details") or {}
    warnings = list(state.get("warnings") or [])
    logs = list(state.get("agent_logs") or [])
    service_modes = dict(state.get("service_modes") or {})

    destination = details.get("destination", "Goa")
    origin = details.get("origin", "Hyderabad")
    start_date = details.get("start_date", date.today().isoformat())
    duration_days = max(1, min(14, int(details.get("duration_days", 5))))
    travelers = int(details.get("travelers", 2))
    budget = float(details.get("budget", 50000.0))
    travel_style = details.get("travel_style", "Standard")
    interests = details.get("interests") or ["Sightseeing", "Local Food"]
    additional = details.get("additional_requirements") or ""

    llm = GroqLLMService()
    tavily = TavilySearchService()
    itinerary: list[dict[str, Any]] | None = None
    mode = "demo"
    status = "completed"

    if llm.is_available:
        research_context = ""
        if tavily.is_available:
            results, _ = tavily.research_destination(destination, interests)
            if results:
                research_context = "\nWeb context:\n" + "\n".join(
                    f"- {r.get('title', '')}: {str(r.get('content', ''))[:240]}"
                    for r in results[:3]
                )

        user_prompt = (
            f"Plan a {duration_days}-day trip from {origin} to {destination}.\n"
            f"Dates: starting {start_date}\n"
            f"Travellers: {travelers}\n"
            f"Total trip budget: INR {int(budget)}\n"
            f"Travel style: {travel_style}\n"
            f"Interests: {', '.join(interests)}\n"
            f"Additional requirements: {additional or 'Balanced pace with authentic local experiences.'}\n"
            f"{research_context}"
        )

        parsed, err = llm.invoke_json(ITINERARY_SYSTEM_PROMPT, user_prompt, temperature=0.4)
        raw_days = parsed.get("itinerary") if isinstance(parsed, dict) else None
        if raw_days and isinstance(raw_days, list):
            normalized_days: list[dict[str, Any]] = []
            for idx, day in enumerate(raw_days[:duration_days]):
                raw_acts = day.get("activities") or []
                clean_acts: list[dict[str, Any]] = []
                slot_names = ["Morning", "Afternoon", "Evening"]
                for a_idx, act in enumerate(raw_acts[:3]):
                    tod = act.get("time_of_day")
                    if tod not in slot_names:
                        tod = slot_names[a_idx % 3]
                    try:
                        cost = max(0.0, float(act.get("estimated_cost") or 0))
                    except Exception:
                        cost = 500.0
                    clean_acts.append(
                        {
                            "time_of_day": tod,
                            "time_range": str(act.get("time_range") or "Flexible"),
                            "title": str(act.get("title") or f"{destination} Exploration"),
                            "description": str(act.get("description") or ""),
                            "location": str(act.get("location") or destination),
                            "duration": str(act.get("duration") or "2.5 hrs"),
                            "estimated_cost": round(cost, 0),
                            "category": str(act.get("category") or "Sightseeing"),
                            "weather_backup": str(act.get("weather_backup") or "Nearby indoor cafe or gallery."),
                            "food_recommendation": str(act.get("food_recommendation") or "Try a top-rated local eatery."),
                        }
                    )
                if clean_acts:
                    daily_total = sum(a["estimated_cost"] for a in clean_acts)
                    normalized_days.append(
                        {
                            "day_number": idx + 1,
                            "date": _safe_date(start_date, idx),
                            "theme": str(day.get("theme") or f"Day {idx + 1} in {destination}"),
                            "summary": str(day.get("summary") or ""),
                            "activities": clean_acts,
                            "daily_estimated_cost": round(daily_total, 0),
                            "transport_tip": str(day.get("transport_tip") or "Use local taxis or app-based rides."),
                        }
                    )
            if normalized_days:
                itinerary = normalized_days
                mode = "live"
        elif err:
            warnings.append(err)
            status = "fallback"

    if not itinerary:
        itinerary = get_demo_itinerary(
            destination=destination,
            start_date=start_date,
            duration_days=duration_days,
            travelers=travelers,
            interests=interests,
            travel_style=travel_style,
        )

    service_modes["itinerary_agent"] = mode
    total_activities = sum(len(d.get("activities", [])) for d in itinerary)
    elapsed = int((time.perf_counter() - started) * 1000)

    logs.append(
        {
            "agent_name": "itinerary_agent",
            "display_name": "Itinerary Agent",
            "status": status,
            "message": (
                f"Crafted a {len(itinerary)}-day itinerary ({total_activities} curated activities) "
                f"tailored to {', '.join(interests[:3])} [{'Groq LLM' if mode == 'live' else 'Demo Engine'}]."
            ),
            "duration_ms": max(18, elapsed),
            "mode": mode,
        }
    )

    return {
        "itinerary": itinerary,
        "warnings": warnings,
        "agent_logs": logs,
        "service_modes": service_modes,
    }
