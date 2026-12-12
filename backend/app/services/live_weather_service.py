"""External live weather and official alert integration service.

Integrates Open-Meteo for live Hubballi weather and hourly precipitation,
and provides honest status reporting for IMD (requires API key) and NDMA SACHET.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

WMO_WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
}

_weather_cache: dict[str, dict[str, Any]] = {}


def clear_weather_cache() -> None:
    """Clear the in-memory weather cache (used in tests)."""
    _weather_cache.clear()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


async def fetch_open_meteo_weather(
    latitude: float = 15.3647,
    longitude: float = 75.1240,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Fetch live weather from Open-Meteo with bounded retries and stale-cache fallback."""
    cache_key = f"{latitude:.3f},{longitude:.3f}"
    now = _utc_now()
    cached = _weather_cache.get(cache_key)

    if cached and not force_refresh:
        expires_at = datetime.fromisoformat(cached["next_refresh_at"])
        if now < expires_at:
            return {**cached, "is_stale": False, "data_origin": "live_cached"}

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": (
            "temperature_2m,relative_humidity_2m,rain,precipitation,"
            "weather_code,wind_speed_10m,wind_direction_10m"
        ),
        "hourly": "precipitation,precipitation_probability",
        "forecast_days": 1,
        "timezone": "auto",
    }

    last_error: str | None = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(OPEN_METEO_URL, params=params)
                response.raise_for_status()
                payload = response.json()

            current = payload.get("current")
            if not isinstance(current, dict) or "temperature_2m" not in current:
                raise ValueError("Missing 'current' weather block in Open-Meteo response")

            hourly = payload.get("hourly") or {}
            hourly_times = hourly.get("time") or []
            hourly_precip = hourly.get("precipitation") or []
            hourly_prob = hourly.get("precipitation_probability") or []

            forecast_slice = [
                {
                    "time": t,
                    "precipitation_mm": hourly_precip[i] if i < len(hourly_precip) else None,
                    "probability_pct": hourly_prob[i] if i < len(hourly_prob) else None,
                }
                for i, t in enumerate(hourly_times[:6])
            ]

            code = int(current.get("weather_code", 0))
            next_refresh = now + timedelta(seconds=settings.live_weather_cache_ttl_seconds)
            normalized = {
                "status": "ok",
                "source": "Open-Meteo",
                "data_origin": "live_external",
                "is_stale": False,
                "latitude": latitude,
                "longitude": longitude,
                "fetched_at": now.isoformat(),
                "next_refresh_at": next_refresh.isoformat(),
                "temperature_c": current.get("temperature_2m"),
                "relative_humidity_pct": current.get("relative_humidity_2m"),
                "rain_mm": current.get("rain"),
                "precipitation_mm": current.get("precipitation"),
                "wind_speed_kmh": current.get("wind_speed_10m"),
                "wind_direction_deg": current.get("wind_direction_10m"),
                "weather_code": code,
                "condition": WMO_WEATHER_CODES.get(code, f"Code {code}"),
                "hourly_forecast": forecast_slice,
                "error": None,
            }
            _weather_cache[cache_key] = normalized
            return normalized
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            last_error = str(exc)
            logger.warning("Open-Meteo fetch attempt %s failed: %s", attempt + 1, last_error)

    if cached:
        return {
            **cached,
            "status": "stale",
            "is_stale": True,
            "data_origin": "cached_stale",
            "error": f"Provider unavailable ({last_error}); showing last cached snapshot.",
        }

    return {
        "status": "unavailable",
        "source": "Open-Meteo",
        "data_origin": "unavailable",
        "is_stale": False,
        "latitude": latitude,
        "longitude": longitude,
        "fetched_at": None,
        "next_refresh_at": None,
        "temperature_c": None,
        "relative_humidity_pct": None,
        "rain_mm": None,
        "precipitation_mm": None,
        "wind_speed_kmh": None,
        "wind_direction_deg": None,
        "weather_code": None,
        "condition": "Unavailable",
        "hourly_forecast": [],
        "error": f"Unable to retrieve live weather from Open-Meteo: {last_error}",
    }


def get_official_imd_status() -> dict[str, Any]:
    """Return honest IMD warning feed status based on configured credentials."""
    if not settings.imd_api_key.strip():
        return {
            "status": "credentials_required",
            "source": "India Meteorological Department (IMD)",
            "portal_url": "https://mausam.imd.gov.in/",
            "warnings": [],
            "message": (
                "Official IMD API credentials (IMD_API_KEY) are not configured. "
                "No live IMD warnings are fetched."
            ),
        }
    return {
        "status": "configured_not_polled",
        "source": "India Meteorological Department (IMD)",
        "portal_url": "https://mausam.imd.gov.in/",
        "warnings": [],
        "message": "IMD API key is configured; district-level polling requires registered endpoint access.",
    }


def get_ndma_sachet_status() -> dict[str, Any]:
    """Return honest NDMA SACHET portal status without scraping or fabricating alerts."""
    return {
        "status": "external_portal_only",
        "source": "NDMA SACHET",
        "portal_url": "https://sachet.ndma.gov.in/",
        "alerts": [],
        "message": (
            "No public unauthenticated machine-readable NDMA SACHET API is integrated. "
            "Refer to the official SACHET portal for Karnataka district alerts."
        ),
    }
