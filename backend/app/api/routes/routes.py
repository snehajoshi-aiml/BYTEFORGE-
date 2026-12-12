"""REST API endpoints for flood-safe route calculation and synthetic road network."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.schemas.route import (
    RoadNetworkResponse,
    RouteCalculateRequest,
    RouteCalculationResponse,
)
from app.services.routing_service import (
    RouteCalculationError,
    RouteOutOfCoverageError,
    TrackedRouteNotFoundError,
    calculate_safe_route,
    get_road_network,
    get_tracked_route,
)

router = APIRouter(prefix="/routes", tags=["routes"])


@router.get("/network", response_model=RoadNetworkResponse)
def fetch_road_network() -> RoadNetworkResponse:
    """Return the synthetic road network and live hazard-blocked segment states."""
    return get_road_network()


@router.post("/calculate", response_model=RouteCalculationResponse)
def calculate_route(payload: RouteCalculateRequest) -> RouteCalculationResponse:
    """Calculate the safest shortest path to an eligible open shelter."""
    try:
        return calculate_safe_route(payload)
    except RouteOutOfCoverageError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except RouteCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get("/{route_id}", response_model=RouteCalculationResponse)
def fetch_tracked_route(route_id: str) -> RouteCalculationResponse:
    """Retrieve a calculated route, including any automatic hazard recalculation."""
    try:
        return get_tracked_route(route_id)
    except TrackedRouteNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except RouteCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
