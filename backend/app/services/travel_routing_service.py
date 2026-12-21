"""Context-aware travel intent parser and optional Google Maps Routes integration."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

_MODE_MAP = {
    "train": "train",
    "rail": "train",
    "flight": "flight",
    "fly": "flight",
    "plane": "flight",
    "airport": "flight",
    "bus": "transit",
    "metro": "transit",
    "subway": "transit",
    "transit": "transit",
    "car": "drive",
    "drive": "drive",
    "driving": "drive",
    "cab": "drive",
    "taxi": "drive",
    "uber": "drive",
    "walk": "walk",
    "walking": "walk",
    "bike": "bike",
    "bicycle": "bike",
    "cycle": "bike",
}

_GOOGLE_MODE = {
    "drive": "DRIVE",
    "transit": "TRANSIT",
    "walk": "WALK",
    "bike": "BICYCLE",
}

_DEST_RE = re.compile(
    r"\b(?:to|in|visiting|visit|going to|heading to|travelling to|traveling to|trip to)\s+"
    r"([A-Za-z][A-Za-z\s]{1,40}?)(?=\s+(?:tomorrow|today|tonight|this|next|on|at|by|for|in|with)\b|[.,!?]|$)",
    re.IGNORECASE,
)
_ORIGIN_RE = re.compile(
    r"\bfrom\s+([A-Za-z][A-Za-z\s]{1,40}?)(?=\s+(?:to|tomorrow|today|on|at|by)\b|[.,!?]|$)",
    re.IGNORECASE,
)
_TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", re.IGNORECASE)
_WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


@dataclass
class RouteEstimate:
    duration_minutes: int | None
    source: str  # "google_maps" | "estimate_unknown"
    summary: str


class TravelRoutingService:
    """Computes real travel durations when Google Maps Routes API is configured; never invents them."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    def routing_configured(self) -> bool:
        return self.settings.routing_configured

    def compute_route_duration(
        self,
        *,
        origin: str | None,
        destination: str,
        transport_mode: str = "drive",
    ) -> RouteEstimate:
        if not origin or not destination:
            return RouteEstimate(
                duration_minutes=None,
                source="estimate_unknown",
                summary="Origin or destination missing; enter expected travel duration manually.",
            )
        if not self.routing_configured:
            return RouteEstimate(
                duration_minutes=None,
                source="estimate_unknown",
                summary="Live routing is not configured (set GOOGLE_MAPS_API_KEY). Duration not estimated.",
            )

        g_mode = _GOOGLE_MODE.get(transport_mode)
        if not g_mode:
            return RouteEstimate(
                duration_minutes=None,
                source="estimate_unknown",
                summary=f"Automated road routing does not cover '{transport_mode}' schedules. Enter duration manually.",
            )

        url = f"{self.settings.google_maps_base_url.rstrip('/')}/directions/v2:computeRoutes"
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.settings.google_maps_api_key or "",
            "X-Goog-FieldMask": "routes.duration,routes.distanceMeters",
        }
        body = {
            "origin": {"address": origin},
            "destination": {"address": destination},
            "travelMode": g_mode,
        }
        try:
            with httpx.Client(timeout=10.0) as client:
                res = client.post(url, headers=headers, json=body)
                res.raise_for_status()
                data = res.json()
            routes = data.get("routes") or []
            if not routes:
                return RouteEstimate(
                    duration_minutes=None,
                    source="estimate_unknown",
                    summary="No route returned by routing provider; please enter duration manually.",
                )
            dur_str = str(routes[0].get("duration") or "")
            if dur_str.endswith("s"):
                secs = int(float(dur_str[:-1]))
                mins = max(1, round(secs / 60))
                return RouteEstimate(
                    duration_minutes=mins,
                    source="google_maps",
                    summary=f"Route duration from Google Maps ({g_mode.lower()}): {mins} min.",
                )
        except Exception as exc:
            logger.warning("Routing provider lookup failed", extra={"extra_data": {"error": type(exc).__name__}})
        return RouteEstimate(
            duration_minutes=None,
            source="estimate_unknown",
            summary="Could not reach routing provider; please provide expected travel duration.",
        )

    def parse_travel_text(self, text: str, today_local: date) -> dict[str, Any]:
        """Extract destination, origin, date, time hint, and transport mode from natural text."""
        lower = text.lower()
        mode = "other"
        for kw, mapped in _MODE_MAP.items():
            if re.search(rf"\b{re.escape(kw)}\b", lower):
                mode = mapped
                break

        dest_match = _DEST_RE.search(text)
        destination = dest_match.group(1).strip(" .,!?") if dest_match else None
        # Filter non-place stopwords like "the gym" -> keep meaningful labels
        origin_match = _ORIGIN_RE.search(text)
        origin = origin_match.group(1).strip(" .,!?") if origin_match else None

        travel_date: date | None = None
        if "tomorrow" in lower:
            travel_date = today_local + timedelta(days=1)
        elif "today" in lower or "tonight" in lower:
            travel_date = today_local
        elif "this weekend" in lower:
            days_until_sat = (5 - today_local.weekday()) % 7
            travel_date = today_local + timedelta(days=days_until_sat or 7)
        else:
            for name, idx in _WEEKDAYS.items():
                if name in lower:
                    diff = (idx - today_local.weekday()) % 7
                    if diff == 0 and "next" in lower:
                        diff = 7
                    travel_date = today_local + timedelta(days=diff or 7)
                    break

        departure_hint: str | None = None
        tm = _TIME_RE.search(text)
        if tm:
            hh = int(tm.group(1))
            mm = int(tm.group(2) or "0")
            ap = tm.group(3).lower()
            if ap == "pm" and hh < 12:
                hh += 12
            if ap == "am" and hh == 12:
                hh = 0
            departure_hint = f"{hh:02d}:{mm:02d}"
        elif "morning" in lower:
            departure_hint = "morning"
        elif "afternoon" in lower:
            departure_hint = "afternoon"
        elif "evening" in lower:
            departure_hint = "evening"

        missing: list[str] = []
        if not destination:
            missing.append("destination")
        if travel_date is None:
            missing.append("travel_date")
        if not departure_hint:
            missing.append("departure_time")
        if mode == "other":
            missing.append("transport_mode")

        follow_up: str | None = None
        if missing:
            prompts = {
                "destination": "where you're heading",
                "travel_date": "which date you're travelling",
                "departure_time": "your expected departure/return time",
                "transport_mode": "your transport mode (train, flight, drive, transit)",
            }
            needed = ", ".join(prompts[m] for m in missing[:3])
            follow_up = f"To fit this accurately into your schedule, could you confirm {needed}?"

        route_est = (
            self.compute_route_duration(origin=origin, destination=destination, transport_mode=mode)
            if (origin and destination)
            else RouteEstimate(None, "estimate_unknown", "")
        )
        return {
            "destination": destination,
            "origin": origin,
            "travel_date": travel_date,
            "departure_hint": departure_hint,
            "transport_mode": mode,
            "missing_fields": missing,
            "follow_up_question": follow_up,
            "routing_configured": self.routing_configured,
            "route_duration_minutes": route_est.duration_minutes,
            "duration_source": route_est.source,
        }
