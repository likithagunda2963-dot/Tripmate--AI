"""Agent 1: Travel Request Agent.

Understands natural-language travel prompts, extracts structured requirements
(origin, destination, dates, duration, travellers, budget, style, interests),
validates defaults, and handles follow-up refinement messages.
"""

from __future__ import annotations

import re
import time
from datetime import date, timedelta
from typing import Any

from app.models import TripState
from app.services.demo_data import get_iata_code
from app.services.llm import GroqLLMService

INTEREST_KEYWORDS = {
    "beach": "Beaches",
    "beaches": "Beaches",
    "coast": "Beaches",
    "sea": "Beaches",
    "adventure": "Adventure",
    "water sports": "Adventure",
    "trek": "Adventure",
    "hiking": "Adventure",
    "rafting": "Adventure",
    "food": "Local Food",
    "local food": "Local Food",
    "cuisine": "Local Food",
    "street food": "Local Food",
    "seafood": "Local Food",
    "cafe": "Cafes & Food",
    "culture": "Culture",
    "heritage": "Heritage",
    "temple": "Culture",
    "fort": "Sightseeing",
    "history": "Heritage",
    "museum": "Culture",
    "nightlife": "Nightlife",
    "party": "Nightlife",
    "shopping": "Shopping",
    "market": "Shopping",
    "nature": "Nature",
    "waterfall": "Nature",
    "wildlife": "Nature",
    "relax": "Relaxation",
    "spa": "Wellness & Spa",
    "wellness": "Wellness & Spa",
    "photography": "Photography",
    "sunset": "Sightseeing",
    "cruise": "Cruises",
    "scuba": "Water Sports",
    "parasailing": "Water Sports",
}

STYLE_PATTERNS: list[tuple[str, str]] = [
    (r"\b(luxury|luxurious|5[\s-]?star|five[\s-]?star|premium|upscale|lavish)\b", "Luxury"),
    (r"\b(adventure|adventurous|thrill|water\s+sports|trek(?:king)?|hiking|rafting)\b", "Adventure"),
    (r"\b(relax(?:ing|ation)?|peaceful|chill|honeymoon|spa|retreat|leisurely)\b", "Relaxation"),
    (r"\b(family|kids|children|parents)\b", "Family"),
    (
        r"\b(budget[\s-]?friendly|low[\s-]?budget|on\s+a\s+budget|budget\s+(?:trip|stay|hotel|travel|option|plan)|cheap|affordable|backpack(?:er|ing)?|economical)\b",
        "Budget",
    ),
]

SYSTEM_PROMPT = """You are the Travel Request Agent for TripMate AI.
Extract structured travel requirements from the user's request and return ONLY valid JSON with these keys:
{
  "origin": "city name or empty string",
  "destination": "city name or empty string",
  "duration_days": integer or null,
  "travelers": integer or null,
  "budget": number in INR or null,
  "travel_style": "Budget" | "Standard" | "Luxury" | "Adventure" | "Relaxation" | "Family" | null,
  "interests": ["interest1", "interest2"],
  "additional_requirements": "short string"
}
Interpret ₹50,000, 50k, 50000 INR as 50000. Do not include any commentary outside JSON."""


def _parse_nl_heuristically(text: str) -> dict[str, Any]:
    """Deterministic fallback parser for natural language travel requests."""
    if not text:
        return {}

    result: dict[str, Any] = {}
    lower = text.lower()

    # Origin -> Destination: "from X to Y"
    route_match = re.search(
        r"\bfrom\s+([a-zA-Z\s]{2,25}?)\s+to\s+([a-zA-Z\s]{2,25}?)(?:\s+for|\s+with|\s+on|\s+in|\s+under|\s+budget|[.,;]|$)",
        text,
        flags=re.I,
    )
    if route_match:
        result["origin"] = route_match.group(1).strip().title()
        result["destination"] = route_match.group(2).strip().title()
    else:
        to_match = re.search(
            r"\btrip\s+to\s+([a-zA-Z\s]{2,25}?)(?:\s+for|\s+with|\s+on|\s+in|\s+from|[.,;]|$)",
            text,
            flags=re.I,
        )
        if to_match:
            result["destination"] = to_match.group(1).strip().title()
        else:
            arrow_match = re.search(
                r"\b([a-zA-Z]{3,20})\s*(?:->|→)\s*([a-zA-Z]{3,20})\b",
                text,
            )
            if arrow_match:
                result["origin"] = arrow_match.group(1).strip().title()
                result["destination"] = arrow_match.group(2).strip().title()

    # Duration: "5-day", "5 days", "4 nights"
    day_match = re.search(r"(\d{1,2})\s*[-\s]?\s*days?\b", lower)
    if day_match:
        result["duration_days"] = max(1, min(21, int(day_match.group(1))))
    else:
        night_match = re.search(r"(\d{1,2})\s*[-\s]?\s*nights?\b", lower)
        if night_match:
            result["duration_days"] = max(1, min(21, int(night_match.group(1)) + 1))

    # Travellers: "for 2 people", "3 travelers", "couple", "solo"
    trav_match = re.search(
        r"(\d{1,2})\s*(?:people|persons|travellers|travelers|adults|friends|guests|members)\b",
        lower,
    )
    if trav_match:
        result["travelers"] = max(1, min(20, int(trav_match.group(1))))
    elif any(w in lower for w in ("couple", "honeymoon", "me and my partner", "husband", "wife")):
        result["travelers"] = 2
    elif any(w in lower for w in ("solo", "just me", "myself")):
        result["travelers"] = 1
    elif "family" in lower:
        result["travelers"] = 4

    # Budget: "₹50,000", "Rs 50000", "50k", "budget of 60,000", "1.2 lakh"
    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakhs?|lacs?)\b", lower)
    k_match = re.search(r"(?:₹|rs\.?|inr|budget(?:\s+of)?|under)?\s*(\d+(?:\.\d+)?)\s*k\b", lower)
    num_match = re.search(
        r"(?:₹|rs\.?|inr|budget(?:\s+of|\s+is|:)?|under|around)\s*([\d,]{4,10})",
        lower,
    )
    if lakh_match:
        result["budget"] = float(lakh_match.group(1)) * 100000
    elif num_match:
        result["budget"] = float(num_match.group(1).replace(",", ""))
    elif k_match:
        result["budget"] = float(k_match.group(1)) * 1000

    # Style — match explicit phrases and avoid colliding with "with a budget of ₹50,000"
    for pattern, style in STYLE_PATTERNS:
        if re.search(pattern, lower):
            result["travel_style"] = style
            break

    # Interests
    found_interests: list[str] = []
    for kw, label in INTEREST_KEYWORDS.items():
        if kw in lower and label not in found_interests:
            found_interests.append(label)
    if found_interests:
        result["interests"] = found_interests[:8]

    return result


def run_travel_request_agent(state: TripState) -> dict[str, Any]:
    """Parse, validate, and normalize the user's travel requirements."""
    started = time.perf_counter()
    raw = state.get("raw_request") or {}
    continuation = (state.get("continuation_message") or "").strip()
    existing = state.get("trip_details") or {}
    warnings = list(state.get("warnings") or [])
    logs = list(state.get("agent_logs") or [])
    service_modes = dict(state.get("service_modes") or {})

    nl_query = (raw.get("natural_language_query") or "").strip()
    source_text = f"{nl_query} {continuation}".strip() if continuation else nl_query

    llm = GroqLLMService()
    extracted: dict[str, Any] = {}
    mode = "demo"
    used_llm = False

    if source_text and llm.is_available:
        llm_data, llm_err = llm.invoke_json(
            SYSTEM_PROMPT,
            f"User request: {source_text}",
            temperature=0.1,
        )
        if llm_data:
            extracted = llm_data
            mode = "live"
            used_llm = True
        elif llm_err:
            warnings.append(llm_err)

    # Always merge deterministic regex parsing to fill any gaps safely
    heuristic = _parse_nl_heuristically(source_text)
    for k, v in heuristic.items():
        if v and not extracted.get(k):
            extracted[k] = v

    # Resolve fields in priority order: continuation override -> explicit form -> existing -> extracted -> smart default
    origin = (
        raw.get("origin")
        or existing.get("origin")
        or extracted.get("origin")
        or "Hyderabad"
    ).strip().title()

    destination = (
        raw.get("destination")
        or existing.get("destination")
        or extracted.get("destination")
        or "Goa"
    ).strip().title()

    # Handle travel dates & duration cleanly
    default_start = date.today() + timedelta(days=14)
    duration_days = (
        extracted.get("duration_days")
        or existing.get("duration_days")
        or 5
    )
    try:
        duration_days = max(1, min(21, int(duration_days)))
    except Exception:
        duration_days = 5

    start_raw = raw.get("start_date") or existing.get("start_date") or ""
    end_raw = raw.get("end_date") or existing.get("end_date") or ""

    if start_raw and end_raw:
        try:
            sd = date.fromisoformat(start_raw)
            ed = date.fromisoformat(end_raw)
            if ed < sd:
                ed = sd + timedelta(days=duration_days - 1)
                warnings.append("Return date was earlier than departure; adjusted automatically.")
            duration_days = max(1, min(21, (ed - sd).days + 1))
        except ValueError:
            sd = default_start
            ed = sd + timedelta(days=duration_days - 1)
            warnings.append("Invalid travel dates provided; using upcoming sample dates.")
    elif start_raw:
        try:
            sd = date.fromisoformat(start_raw)
        except ValueError:
            sd = default_start
        ed = sd + timedelta(days=duration_days - 1)
    else:
        sd = default_start
        ed = sd + timedelta(days=duration_days - 1)

    travelers_val = (
        raw.get("travelers")
        or (extracted.get("travelers") if continuation else None)
        or existing.get("travelers")
        or extracted.get("travelers")
        or 2
    )
    try:
        travelers = max(1, min(20, int(travelers_val)))
    except Exception:
        travelers = 2

    budget_val = (
        raw.get("budget")
        or (extracted.get("budget") if continuation else None)
        or existing.get("budget")
        or extracted.get("budget")
        or (25000 * travelers)
    )
    try:
        budget = max(5000.0, float(budget_val))
    except Exception:
        budget = 50000.0

    travel_style = (
        raw.get("travel_style")
        or (extracted.get("travel_style") if continuation else None)
        or existing.get("travel_style")
        or extracted.get("travel_style")
        or ("Budget" if budget / travelers < 16000 else "Standard")
    )

    merged_interests: list[str] = []
    for source_list in (
        raw.get("interests") or [],
        existing.get("interests") or [],
        extracted.get("interests") or [],
    ):
        for item in source_list:
            clean = str(item).strip()
            if clean and clean.lower() not in [x.lower() for x in merged_interests]:
                merged_interests.append(clean)
    if not merged_interests:
        merged_interests = ["Sightseeing", "Local Food", "Culture"]

    additional_notes = " | ".join(
        part
        for part in [
            raw.get("additional_requirements") or existing.get("additional_requirements") or "",
            f"Update request: {continuation}" if continuation else "",
        ]
        if part
    )

    trip_details = {
        "origin": origin,
        "origin_code": get_iata_code(origin),
        "destination": destination,
        "destination_code": get_iata_code(destination),
        "start_date": sd.isoformat(),
        "end_date": ed.isoformat(),
        "duration_days": duration_days,
        "travelers": travelers,
        "budget": round(budget, 2),
        "currency": "INR",
        "travel_style": travel_style,
        "interests": merged_interests[:10],
        "additional_requirements": additional_notes,
        "natural_language_query": nl_query or existing.get("natural_language_query") or "",
        "extracted_from_nl": bool(nl_query),
    }

    service_modes["travel_agent"] = mode
    elapsed = int((time.perf_counter() - started) * 1000)
    logs.append(
        {
            "agent_name": "travel_agent",
            "display_name": "Travel Request Agent",
            "status": "completed" if used_llm or not llm.is_available else "fallback",
            "message": (
                f"Structured {duration_days}-day {travel_style} trip: "
                f"{origin} → {destination} for {travelers} traveller(s), budget ₹{int(budget):,}."
            ),
            "duration_ms": max(12, elapsed),
            "mode": mode,
        }
    )

    return {
        "trip_details": trip_details,
        "warnings": warnings,
        "agent_logs": logs,
        "service_modes": service_modes,
    }
