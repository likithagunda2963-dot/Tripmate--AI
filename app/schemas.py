"""Pydantic schemas for request validation and structured API responses."""

from __future__ import annotations

import html
import re
from datetime import date
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

TravelStyleType = Literal[
    "Budget", "Standard", "Luxury", "Adventure", "Relaxation", "Family"
]


def sanitize_text(value: Optional[str], max_length: int = 1000) -> str:
    """Strip dangerous control characters and escape angle brackets safely."""
    if not value:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", str(value)).strip()
    cleaned = re.sub(r"<script[^>]*>.*?</script>", "", cleaned, flags=re.I | re.S)
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    return html.unescape(cleaned)[:max_length].strip()


class TripPlanRequest(BaseModel):
    """Input payload supporting both structured fields and natural language."""

    natural_language_query: Optional[str] = Field(
        default="",
        max_length=1500,
        description="Free-form travel request in natural language.",
    )
    origin: Optional[str] = Field(default="", max_length=100)
    destination: Optional[str] = Field(default="", max_length=100)
    start_date: Optional[str] = Field(default="", max_length=20)
    end_date: Optional[str] = Field(default="", max_length=20)
    travelers: Optional[int] = Field(default=None, ge=1, le=20)
    budget: Optional[float] = Field(default=None, ge=1000, le=50_000_000)
    travel_style: Optional[TravelStyleType] = Field(default=None)
    interests: Optional[list[str]] = Field(default_factory=list, max_length=15)
    additional_requirements: Optional[str] = Field(default="", max_length=800)

    @field_validator(
        "natural_language_query",
        "origin",
        "destination",
        "additional_requirements",
        mode="before",
    )
    @classmethod
    def _clean_strings(cls, v: Any) -> str:
        return sanitize_text(v, max_length=1500)

    @field_validator("interests", mode="before")
    @classmethod
    def _clean_interests(cls, v: Any) -> list[str]:
        if not v:
            return []
        if isinstance(v, str):
            items = [sanitize_text(part, 60) for part in v.split(",")]
        elif isinstance(v, list):
            items = [sanitize_text(str(part), 60) for part in v]
        else:
            return []
        return [item for item in items if item][:15]

    @model_validator(mode="after")
    def _validate_minimum_input(self) -> "TripPlanRequest":
        has_nl = bool(self.natural_language_query and len(self.natural_language_query) >= 6)
        has_dest = bool(self.destination and len(self.destination) >= 2)
        if not has_nl and not has_dest:
            raise ValueError(
                "Please enter a valid destination or describe your trip in the natural-language box."
            )
        if self.start_date and self.end_date:
            try:
                sd = date.fromisoformat(self.start_date)
                ed = date.fromisoformat(self.end_date)
            except ValueError as exc:
                raise ValueError(
                    "Please enter valid travel dates in YYYY-MM-DD format."
                ) from exc
            if ed < sd:
                raise ValueError("Return date cannot be earlier than the departure date.")
            if (ed - sd).days > 21:
                raise ValueError("Trip duration must be 21 days or fewer for optimal planning.")
        return self


class ContinueTripRequest(BaseModel):
    """Follow-up instruction to refine an existing trip session."""

    message: str = Field(
        ...,
        min_length=3,
        max_length=800,
        description="Refinement request, e.g. 'Switch to a budget hotel' or 'Add local food spots'.",
    )
    budget: Optional[float] = Field(default=None, ge=1000, le=50_000_000)
    travel_style: Optional[TravelStyleType] = Field(default=None)
    travelers: Optional[int] = Field(default=None, ge=1, le=20)

    @field_validator("message", mode="before")
    @classmethod
    def _clean_message(cls, v: Any) -> str:
        return sanitize_text(v, max_length=800)


class TripDetails(BaseModel):
    origin: str
    origin_code: str
    destination: str
    destination_code: str
    start_date: str
    end_date: str
    duration_days: int
    travelers: int
    budget: float
    currency: str = "INR"
    travel_style: str
    interests: list[str]
    additional_requirements: str = ""
    natural_language_query: str = ""
    extracted_from_nl: bool = False


class FlightOption(BaseModel):
    id: str
    airline: str
    flight_number: str
    origin: str
    origin_code: str
    destination: str
    destination_code: str
    departure_time: str
    arrival_time: str
    duration: str
    stops: str = "Non-stop"
    cabin_class: str = "Economy"
    price_per_person: float
    total_price: float
    baggage: str = "15 kg check-in + 7 kg cabin"
    recommended: bool = False
    badge: str = ""
    source: str = "Demo Data"
    notes: str = ""


class HotelOption(BaseModel):
    id: str
    name: str
    category: Literal["Budget", "Recommended", "Premium"]
    location: str
    area: str
    rating: float
    reviews_count: int
    price_per_night: float
    total_price: float
    amenities: list[str]
    highlights: str
    image_url: str
    recommended: bool = False
    source: str = "Demo Data"


class ActivitySlot(BaseModel):
    time_of_day: Literal["Morning", "Afternoon", "Evening"]
    time_range: str
    title: str
    description: str
    location: str
    duration: str
    estimated_cost: float
    category: str
    weather_backup: str = ""
    food_recommendation: str = ""


class DayItinerary(BaseModel):
    day_number: int
    date: str
    theme: str
    summary: str
    activities: list[ActivitySlot]
    daily_estimated_cost: float
    transport_tip: str


class BudgetLineItem(BaseModel):
    category: str
    label: str
    amount: float
    percentage: float
    color: str
    description: str


class BudgetBreakdown(BaseModel):
    flights: float
    accommodation: float
    food: float
    local_transport: float
    activities: float
    miscellaneous: float
    total_estimated: float
    user_budget: float
    difference: float
    status: Literal["Within Budget", "Slightly Over Budget", "Significantly Over Budget"]
    status_color: str
    percentage_used: float
    per_person_cost: float
    breakdown_items: list[BudgetLineItem]
    notes: str = ""


class TravelTips(BaseModel):
    best_time_to_visit: str
    local_transportation: list[str]
    packing_suggestions: list[str]
    safety_tips: list[str]
    local_food_recommendations: list[str]


class RecommendationSummary(BaseModel):
    headline: str
    summary: str
    best_flight: str
    best_hotel: str
    top_activities: list[str]
    why_this_works: list[str]
    money_saving_tips: list[str]
    weather_note: str


class AgentLogEntry(BaseModel):
    agent_name: str
    display_name: str
    status: Literal["completed", "fallback", "warning", "error"]
    message: str
    duration_ms: int
    mode: Literal["live", "demo"] = "demo"


class RevisionEntry(BaseModel):
    timestamp: str
    message: str
    summary: str


class TripPlanResponse(BaseModel):
    thread_id: str
    created_at: str
    updated_at: str
    demo_mode: bool
    trip_details: TripDetails
    flights: list[FlightOption]
    hotels: list[HotelOption]
    itinerary: list[DayItinerary]
    budget: BudgetBreakdown
    recommendation: RecommendationSummary
    travel_tips: TravelTips
    agent_logs: list[AgentLogEntry]
    warnings: list[str]
    revision_history: list[RevisionEntry] = Field(default_factory=list)
    service_modes: dict[str, str] = Field(default_factory=dict)


class SavedTripSummary(BaseModel):
    thread_id: str
    origin: str
    destination: str
    start_date: str
    end_date: str
    duration_days: int
    travelers: int
    budget: float
    estimated_total: float
    budget_status: str
    travel_style: str
    created_at: str
    updated_at: str
    demo_mode: bool
    headline: str


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    demo_mode: bool
    services: dict[str, dict[str, Any]]
