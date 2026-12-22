"""Tavily travel research service with graceful fallback."""

from __future__ import annotations

from typing import Any, Optional

from app.config import get_settings


class TavilySearchService:
    """Researches hotels, attractions, and destination tips via Tavily."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_available(self) -> bool:
        return self.settings.has_tavily

    def research_hotels(
        self, destination: str, travel_style: str, budget_per_night: float
    ) -> tuple[Optional[list[dict[str, Any]]], Optional[str]]:
        """Query Tavily for top hotel recommendations in a destination."""
        if not self.is_available:
            return (
                None,
                "Travel research service not configured. Showing curated demo hotels.",
            )

        query = (
            f"Best {travel_style.lower()} hotels in {destination} around "
            f"INR {int(budget_per_night)} per night with ratings and amenities"
        )
        return self._run_search(query, max_results=5)

    def research_destination(
        self, destination: str, interests: list[str]
    ) -> tuple[Optional[list[dict[str, Any]]], Optional[str]]:
        """Query Tavily for top things to do, local food, and practical tips."""
        if not self.is_available:
            return None, "Travel research service not configured. Using curated guides."

        interests_text = ", ".join(interests[:4]) if interests else "sightseeing and local food"
        query = f"{destination} travel guide best {interests_text} local tips"
        return self._run_search(query, max_results=4)

    def _run_search(
        self, query: str, max_results: int = 5
    ) -> tuple[Optional[list[dict[str, Any]]], Optional[str]]:
        try:
            from tavily import TavilyClient

            client = TavilyClient(api_key=self.settings.tavily_api_key)
            response = client.search(
                query=query,
                search_depth="basic",
                max_results=max_results,
            )
            results = response.get("results") or []
            if not results:
                return None, "Travel research service returned no results. Using curated options."
            return results, None
        except ImportError:
            return None, "Travel research package is unavailable. Showing curated options."
        except Exception:
            return (
                None,
                "Travel research service is temporarily unavailable. Showing curated recommendations.",
            )
