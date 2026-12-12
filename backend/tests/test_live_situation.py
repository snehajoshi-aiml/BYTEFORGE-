"""Mocked tests for Open-Meteo live weather, stale-cache fallback, and IMD/SACHET status."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.services.live_weather_service import clear_weather_cache


def test_live_situation_open_meteo_success_and_stale_cache_on_timeout():
    clear_weather_cache()
    sample_payload = {
        "current": {
            "temperature_2m": 28.4,
            "relative_humidity_2m": 72,
            "rain": 1.2,
            "precipitation": 1.2,
            "weather_code": 61,
            "wind_speed_10m": 14.5,
            "wind_direction_10m": 240,
        },
        "hourly": {
            "time": ["2026-12-12T23:00", "2026-12-13T00:00"],
            "precipitation": [1.2, 0.4],
            "precipitation_probability": [60, 35],
        },
    }

    mock_response = AsyncMock()
    mock_response.raise_for_status = lambda: None
    mock_response.json = lambda: sample_payload

    with patch("app.services.live_weather_service.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.get.return_value = mock_response
        mock_client_cls.return_value = mock_client

        client = TestClient(app)
        res = client.get("/api/live/situation")
        assert res.status_code == 200
        data = res.json()
        assert data["weather"]["status"] == "ok"
        assert data["weather"]["source"] == "Open-Meteo"
        assert data["weather"]["temperature_c"] == 28.4
        assert data["weather"]["condition"] == "Slight rain"
        assert data["official_warnings"]["status"] == "credentials_required"
        assert data["national_alerts"]["status"] == "external_portal_only"

    # Now simulate provider timeout with force_refresh=true -> stale cache fallback
    with patch("app.services.live_weather_service.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.get.side_effect = httpx.ReadTimeout("Timed out")
        mock_client_cls.return_value = mock_client

        client = TestClient(app)
        res = client.get("/api/live/situation?force_refresh=true")
        assert res.status_code == 200
        data = res.json()
        assert data["weather"]["status"] == "stale"
        assert data["weather"]["is_stale"] is True
        assert data["weather"]["temperature_c"] == 28.4


def test_live_situation_invalid_provider_response_without_cache():
    clear_weather_cache()
    mock_response = AsyncMock()
    mock_response.raise_for_status = lambda: None
    mock_response.json = lambda: {"unexpected": "payload"}

    with patch("app.services.live_weather_service.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.get.return_value = mock_response
        mock_client_cls.return_value = mock_client

        client = TestClient(app)
        res = client.get("/api/live/situation")
        assert res.status_code == 200
        data = res.json()
        assert data["weather"]["status"] == "unavailable"
        assert data["weather"]["temperature_c"] is None
