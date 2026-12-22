"""Shared state definitions and database table models for TripMate AI."""

from __future__ import annotations

from typing import Any, TypedDict

try:
    from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text
    from sqlalchemy.orm import declarative_base
    from sqlalchemy.sql import func

    Base = declarative_base()

    class TripSessionRecord(Base):
        """Relational record representing a persisted TripMate AI workflow session."""

        __tablename__ = "tripmate_sessions"

        thread_id = Column(String(64), primary_key=True, index=True)
        origin = Column(String(120), nullable=False)
        destination = Column(String(120), nullable=False, index=True)
        start_date = Column(String(20), nullable=False)
        end_date = Column(String(20), nullable=False)
        duration_days = Column(Integer, nullable=False, default=1)
        travelers = Column(Integer, nullable=False, default=1)
        budget = Column(Float, nullable=False, default=0.0)
        estimated_total = Column(Float, nullable=False, default=0.0)
        budget_status = Column(String(40), nullable=False, default="Within Budget")
        travel_style = Column(String(40), nullable=False, default="Standard")
        demo_mode = Column(Boolean, nullable=False, default=True)
        headline = Column(String(280), nullable=False, default="")
        state_json = Column(Text, nullable=False)
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(
            DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
        )

except ImportError:
    Base = None
    TripSessionRecord = None


class TripState(TypedDict, total=False):
    """Shared state object passed between all agents in the LangGraph workflow."""

    # Session metadata
    thread_id: str
    created_at: str
    updated_at: str
    demo_mode: bool

    # Raw input & continuation context
    raw_request: dict[str, Any]
    continuation_message: str
    revision_history: list[dict[str, str]]

    # Structured output populated step-by-step by each specialised agent
    trip_details: dict[str, Any]
    flights: list[dict[str, Any]]
    hotels: list[dict[str, Any]]
    itinerary: list[dict[str, Any]]
    budget: dict[str, Any]
    recommendation: dict[str, Any]
    travel_tips: dict[str, Any]

    # Observability, graceful fallback warnings & modes
    agent_logs: list[dict[str, Any]]
    warnings: list[str]
    service_modes: dict[str, str]
    validation_errors: list[str]
