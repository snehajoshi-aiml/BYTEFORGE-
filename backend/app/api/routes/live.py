"""Live external weather and official alert status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.services.live_weather_service import (
    fetch_open_meteo_weather,
    get_ndma_sachet_status,
    get_official_imd_status,
)

router = APIRouter(prefix="/live", tags=["live"])


@router.get("/situation")
async def get_live_situation(
    lat: float = Query(default=15.3647, ge=-90.0, le=90.0),
    lon: float = Query(default=75.1240, ge=-180.0, le=180.0),
    force_refresh: bool = Query(default=False),
) -> dict:
    """Return live Open-Meteo weather plus honest IMD and NDMA SACHET status."""
    weather = await fetch_open_meteo_weather(
        latitude=lat,
        longitude=lon,
        force_refresh=force_refresh,
    )
    return {
        "weather": weather,
        "official_warnings": get_official_imd_status(),
        "national_alerts": get_ndma_sachet_status(),
    }
