"""AviationStack flight search service with graceful fallback."""

from __future__ import annotations

from typing import Any, Optional

import httpx

from app.config import get_settings


class AviationStackService:
    """Fetches real-time / scheduled flight routes from AviationStack."""

    BASE_URL = "http://api.aviationstack.com/v1/flights"

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_available(self) -> bool:
        return self.settings.has_aviationstack

    def search_flights(
        self,
        origin_code: str,
        destination_code: str,
        travelers: int = 1,
        base_price_hint: float = 6200.0,
    ) -> tuple[Optional[list[dict[str, Any]]], Optional[str]]:
        """Query AviationStack for flights between two IATA codes.

        Returns (flight_list, warning_message). Falls back cleanly if unavailable.
        """
        if not self.is_available:
            return (
                None,
                "Unable to retrieve live flight information (API key not set). Showing estimated options.",
            )

        params = {
            "access_key": self.settings.aviationstack_api_key,
            "dep_iata": origin_code.upper(),
            "arr_iata": destination_code.upper(),
            "limit": 6,
        }

        try:
            with httpx.Client(timeout=self.settings.request_timeout_seconds) as client:
                resp = client.get(self.BASE_URL, params=params)
                resp.raise_for_status()
                payload = resp.json()

            if payload.get("error"):
                return (
                    None,
                    "Unable to retrieve live flight information. Showing estimated options.",
                )

            items = payload.get("data") or []
            if not items:
                return (
                    None,
                    "No live schedules found for this route right now. Showing estimated flight options.",
                )

            flights: list[dict[str, Any]] = []
            seen_numbers: set[str] = set()
            for idx, item in enumerate(items):
                flight_info = item.get("flight") or {}
                airline_info = item.get("airline") or {}
                dep = item.get("departure") or {}
                arr = item.get("arrival") or {}

                flight_num = flight_info.get("iata") or f"FL{idx + 101}"
                if flight_num in seen_numbers:
                    continue
                seen_numbers.add(flight_num)

                dep_time = _fmt_time(dep.get("scheduled"), default="07:30")
                arr_time = _fmt_time(arr.get("scheduled"), default="09:05")
                price_factor = 0.92 + (len(flights) * 0.14)
                price_pp = round((base_price_hint * price_factor) / 100) * 100

                flights.append(
                    {
                        "id": f"live-{flight_num.lower()}",
                        "airline": airline_info.get("name") or "Partner Airline",
                        "flight_number": flight_num,
                        "origin": dep.get("airport") or origin_code,
                        "origin_code": origin_code.upper(),
                        "destination": arr.get("airport") or destination_code,
                        "destination_code": destination_code.upper(),
                        "departure_time": dep_time,
                        "arrival_time": arr_time,
                        "duration": "1h 35m (est.)",
                        "stops": "Non-stop",
                        "cabin_class": "Economy",
                        "price_per_person": float(price_pp),
                        "total_price": float(price_pp * max(1, travelers)),
                        "baggage": "15 kg check-in + 7 kg cabin",
                        "recommended": len(flights) == 0,
                        "badge": "Best Value" if len(flights) == 0 else "",
                        "source": "AviationStack Live",
                        "notes": f"Estimated round-trip fare. Schedule status: {item.get('flight_status', 'scheduled').title()}.",
                    }
                )
                if len(flights) >= 4:
                    break

            if not flights:
                return (
                    None,
                    "Unable to retrieve live flight information. Showing estimated options.",
                )

            return flights, None
        except Exception:
            return (
                None,
                "Unable to retrieve live flight information. Showing estimated options.",
            )


def _fmt_time(raw_iso: Optional[str], default: str = "08:00") -> str:
    if not raw_iso or "T" not in str(raw_iso):
        return default
    try:
        return str(raw_iso).split("T")[1][:5]
    except Exception:
        return default
