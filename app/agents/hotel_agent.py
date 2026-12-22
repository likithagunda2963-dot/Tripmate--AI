"""Agent 3: Hotel Agent.

Researches accommodation options using Tavily (and optionally Groq LLM to
structure live snippets), returning Budget, Recommended, and Premium options.
"""

from __future__ import annotations

import time
from typing import Any

from app.models import TripState
from app.services.demo_data import HOTEL_GALLERY, get_demo_hotels
from app.services.llm import GroqLLMService
from app.services.tavily import TavilySearchService

HOTEL_EXTRACT_PROMPT = """You are the Hotel Agent for TripMate AI.
Using the destination details and web research snippets below, return ONLY valid JSON with a "hotels" array of exactly 3 hotels covering categories "Budget", "Recommended", and "Premium":
{
  "hotels": [
    {
      "name": "Real hotel name from snippets or destination",
      "category": "Budget" | "Recommended" | "Premium",
      "location": "Specific neighbourhood, City",
      "area": "Short landmark distance note",
      "rating": 4.5,
      "reviews_count": 850,
      "price_per_night": 3200,
      "amenities": ["Free Wi-Fi", "Breakfast Included", "Pool", "AC"],
      "highlights": "One concise sentence explaining why it fits."
    }
  ]
}
Keep INR pricing realistic for the user's budget and travel style."""


def run_hotel_agent(state: TripState) -> dict[str, Any]:
    """Recommend Budget, Recommended, and Premium accommodation options."""
    started = time.perf_counter()
    details = state.get("trip_details") or {}
    warnings = list(state.get("warnings") or [])
    logs = list(state.get("agent_logs") or [])
    service_modes = dict(state.get("service_modes") or {})

    destination = details.get("destination", "Goa")
    duration_days = int(details.get("duration_days", 5))
    nights = max(1, duration_days - 1)
    travelers = int(details.get("travelers", 2))
    rooms = max(1, (travelers + 1) // 2)
    travel_style = details.get("travel_style", "Standard")
    budget = float(details.get("budget", 50000.0))

    target_per_night = max(1800.0, (budget * 0.28) / max(1, nights * rooms))
    tavily = TavilySearchService()
    llm = GroqLLMService()

    hotels: list[dict[str, Any]] | None = None
    mode = "demo"
    status = "completed"

    if tavily.is_available:
        snippets, warning = tavily.research_hotels(
            destination=destination,
            travel_style=travel_style,
            budget_per_night=target_per_night,
        )
        if warning:
            warnings.append(warning)
        if snippets and llm.is_available:
            condensed = "\n".join(
                f"- {r.get('title', '')}: {str(r.get('content', ''))[:320]}"
                for r in snippets[:5]
            )
            prompt = (
                f"Destination: {destination}\nStyle: {travel_style}\n"
                f"Total trip budget: INR {int(budget)} for {travelers} travellers ({nights} nights).\n"
                f"Target mid-tier night rate: INR {int(target_per_night)}\n\n"
                f"Research snippets:\n{condensed}"
            )
            parsed, llm_err = llm.invoke_json(HOTEL_EXTRACT_PROMPT, prompt, temperature=0.25)
            raw_list = parsed.get("hotels") if isinstance(parsed, dict) else None
            if raw_list and len(raw_list) >= 3:
                preferred_cat = (
                    "Budget"
                    if travel_style == "Budget"
                    else ("Premium" if travel_style == "Luxury" else "Recommended")
                )
                normalized: list[dict[str, Any]] = []
                for idx, item in enumerate(raw_list[:3]):
                    cat = item.get("category") or ["Budget", "Recommended", "Premium"][idx]
                    ppn = float(item.get("price_per_night") or target_per_night)
                    normalized.append(
                        {
                            "id": f"live-hotel-{idx + 1}",
                            "name": str(item.get("name") or f"{destination} Stay {idx + 1}"),
                            "category": cat if cat in ("Budget", "Recommended", "Premium") else "Recommended",
                            "location": str(item.get("location") or destination),
                            "area": str(item.get("area") or "Central area"),
                            "rating": float(min(5.0, max(3.5, float(item.get("rating") or 4.4)))),
                            "reviews_count": int(item.get("reviews_count") or 650),
                            "price_per_night": round(ppn, 0),
                            "total_price": round(ppn * nights * rooms, 0),
                            "amenities": list(item.get("amenities") or ["Free Wi-Fi", "AC"])[:6],
                            "highlights": str(item.get("highlights") or "Well-reviewed option matching your trip."),
                            "image_url": HOTEL_GALLERY[idx % len(HOTEL_GALLERY)],
                            "recommended": cat == preferred_cat,
                            "source": "Tavily Live Research",
                        }
                    )
                hotels = normalized
                mode = "live"
            elif llm_err:
                warnings.append(llm_err)
                status = "fallback"
        elif tavily.is_available and not snippets:
            status = "fallback"

    if not hotels:
        hotels = get_demo_hotels(
            destination=destination,
            nights=nights,
            travelers=travelers,
            travel_style=travel_style,
            budget=budget,
        )

    service_modes["hotel_agent"] = mode
    best = next((h for h in hotels if h.get("recommended")), hotels[0])
    elapsed = int((time.perf_counter() - started) * 1000)

    logs.append(
        {
            "agent_name": "hotel_agent",
            "display_name": "Hotel Agent",
            "status": status,
            "message": (
                f"Curated Budget, Recommended & Premium stays for {nights} night(s) in {destination}. "
                f"Top pick: {best['name']} (₹{int(best['price_per_night']):,}/night) "
                f"[{'Live' if mode == 'live' else 'Demo Data'}]."
            ),
            "duration_ms": max(15, elapsed),
            "mode": mode,
        }
    )

    return {
        "hotels": hotels,
        "warnings": warnings,
        "agent_logs": logs,
        "service_modes": service_modes,
    }
