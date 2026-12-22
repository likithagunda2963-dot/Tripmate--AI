"""Application configuration and environment management.

All API keys and database credentials are read exclusively from environment
variables and are never exposed to frontend templates or client JavaScript.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _clean_env(name: str, default: str = "") -> str:
    value = os.getenv(name, default)
    if not value:
        return ""
    value = value.strip()
    # Treat obvious placeholder strings from .env.example as unset
    placeholders = ("your_", "changeme", "replace_me", "<", "sk-xxx", "gsk_xxx")
    if any(value.lower().startswith(p) for p in placeholders):
        return ""
    return value


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_env: str
    app_secret_key: str
    groq_api_key: str
    groq_model: str
    aviationstack_api_key: str
    tavily_api_key: str
    database_url: str
    sqlite_fallback_path: str
    force_demo_mode: bool
    request_timeout_seconds: float

    @property
    def has_groq(self) -> bool:
        return bool(self.groq_api_key) and not self.force_demo_mode

    @property
    def has_aviationstack(self) -> bool:
        return bool(self.aviationstack_api_key) and not self.force_demo_mode

    @property
    def has_tavily(self) -> bool:
        return bool(self.tavily_api_key) and not self.force_demo_mode

    @property
    def has_postgres(self) -> bool:
        return bool(self.database_url) and self.database_url.startswith(
            ("postgres://", "postgresql://")
        )

    @property
    def is_demo_mode(self) -> bool:
        return not (self.has_groq and self.has_aviationstack and self.has_tavily)

    @property
    def all_services_mocked(self) -> bool:
        return not (self.has_groq or self.has_aviationstack or self.has_tavily)

    def safe_service_status(self) -> dict[str, dict[str, object]]:
        """Return safe integration status metadata without exposing secrets."""
        return {
            "groq": {
                "name": "Groq LLM",
                "configured": self.has_groq,
                "mode": "live" if self.has_groq else "demo",
                "model": self.groq_model if self.has_groq else "Smart Demo Engine",
                "role": "NL Understanding, Itinerary & Recommendations",
            },
            "aviationstack": {
                "name": "AviationStack",
                "configured": self.has_aviationstack,
                "mode": "live" if self.has_aviationstack else "demo",
                "role": "Flight Search & Route Schedules",
            },
            "tavily": {
                "name": "Tavily Search",
                "configured": self.has_tavily,
                "mode": "live" if self.has_tavily else "demo",
                "role": "Hotel & Destination Research",
            },
            "database": {
                "name": "PostgreSQL Checkpoint",
                "configured": self.has_postgres,
                "mode": "postgresql" if self.has_postgres else "sqlite-local",
                "role": "Workflow State & Session Persistence",
            },
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    force_demo = os.getenv("DEMO_MODE", "false").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    timeout_raw = os.getenv("API_TIMEOUT_SECONDS", "15")
    try:
        timeout_val = max(3.0, min(60.0, float(timeout_raw)))
    except ValueError:
        timeout_val = 15.0

    return Settings(
        app_name=os.getenv("APP_NAME", "TripMate AI"),
        app_env=os.getenv("APP_ENV", "development"),
        app_secret_key=_clean_env("APP_SECRET_KEY", "dev-tripmate-local-key"),
        groq_api_key=_clean_env("GROQ_API_KEY"),
        groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
        or "llama-3.3-70b-versatile",
        aviationstack_api_key=_clean_env("AVIATIONSTACK_API_KEY"),
        tavily_api_key=_clean_env("TAVILY_API_KEY"),
        database_url=_clean_env("DATABASE_URL"),
        sqlite_fallback_path=os.getenv(
            "SQLITE_FALLBACK_PATH", str(DATA_DIR / "tripmate_checkpoints.db")
        ),
        force_demo_mode=force_demo,
        request_timeout_seconds=timeout_val,
    )
