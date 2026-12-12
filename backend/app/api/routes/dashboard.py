"""REST API endpoints for aggregated dashboard statistics."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.dashboard import DashboardStatsResponse
from app.services.dashboard_service import get_dashboard_statistics

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
def fetch_dashboard_stats() -> DashboardStatsResponse:
    """Return shelter statistics, active hazards, road accessibility, and alert summaries."""
    return get_dashboard_statistics()
