"""REST API endpoints for hazard reporting and verification workflow."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status

from app.schemas.auth import UserProfile
from app.schemas.hazard import (
    HazardActionPayload,
    HazardCreate,
    HazardResponse,
    HazardSeverity,
    HazardStatus,
    HazardType,
)
from app.services.auth_service import require_roles
from app.services.hazard_service import (
    HazardNotFoundError,
    InvalidHazardTransitionError,
    InvalidRoadSegmentError,
    clear_hazard,
    create_hazard,
    get_hazard_by_id,
    list_hazards,
    reject_hazard,
    verify_hazard,
)
from app.services.realtime_manager import realtime_manager

router = APIRouter(prefix="/hazards", tags=["hazards"])


@router.get("", response_model=list[HazardResponse])
def get_hazards(
    status_filter: HazardStatus | None = Query(default=None, alias="status"),
    severity: HazardSeverity | None = Query(default=None),
    hazard_type: HazardType | None = Query(default=None),
    affects_routing: bool | None = Query(default=None),
) -> list[HazardResponse]:
    """List hazard reports with optional status, severity, type, and routing filters."""
    return list_hazards(
        status_filter=status_filter,
        severity_filter=severity,
        hazard_type_filter=hazard_type,
        affects_routing=affects_routing,
    )


@router.get("/{hazard_id}", response_model=HazardResponse)
def get_hazard(hazard_id: int) -> HazardResponse:
    """Get details and verification metadata for a single hazard report."""
    try:
        return get_hazard_by_id(hazard_id)
    except HazardNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("", response_model=HazardResponse, status_code=status.HTTP_201_CREATED)
def submit_hazard_report(
    payload: HazardCreate,
    _: UserProfile | None = Depends(
        require_roles(
            "citizen",
            "emergency_coordinator",
            "shelter_admin",
            "rescue_volunteer",
            allow_anonymous=True,
        )
    ),
) -> HazardResponse:
    """Submit a new hazard report; all new reports start in pending status."""
    try:
        created = create_hazard(payload)
        realtime_manager.broadcast_from_sync(
            "hazard.reported",
            created.id,
            {"id": created.id, "status": created.status, "severity": created.severity},
        )
        return created
    except InvalidRoadSegmentError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


def _execute_transition(
    hazard_id: int,
    transition_fn,
    action: HazardActionPayload | None,
) -> HazardResponse:
    try:
        return transition_fn(hazard_id, action)
    except HazardNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidRoadSegmentError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except InvalidHazardTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post("/{hazard_id}/verify", response_model=HazardResponse)
def verify_hazard_report(
    hazard_id: int,
    action: HazardActionPayload | None = Body(default=None),
    _: UserProfile | None = Depends(require_roles("emergency_coordinator")),
) -> HazardResponse:
    """Verify a pending hazard report."""
    updated = _execute_transition(hazard_id, verify_hazard, action)
    realtime_manager.broadcast_from_sync(
        "hazard.verified",
        updated.id,
        {
            "id": updated.id,
            "status": updated.status,
            "road_segment_id": updated.road_segment_id,
        },
    )
    return updated


@router.post("/{hazard_id}/reject", response_model=HazardResponse)
def reject_hazard_report(
    hazard_id: int,
    action: HazardActionPayload | None = Body(default=None),
    _: UserProfile | None = Depends(require_roles("emergency_coordinator")),
) -> HazardResponse:
    """Reject a pending hazard report."""
    updated = _execute_transition(hazard_id, reject_hazard, action)
    realtime_manager.broadcast_from_sync(
        "hazard.rejected",
        updated.id,
        {"id": updated.id, "status": updated.status},
    )
    return updated


@router.post("/{hazard_id}/clear", response_model=HazardResponse)
def clear_hazard_report(
    hazard_id: int,
    action: HazardActionPayload | None = Body(default=None),
    _: UserProfile | None = Depends(require_roles("emergency_coordinator")),
) -> HazardResponse:
    """Mark a verified hazard as cleared."""
    updated = _execute_transition(hazard_id, clear_hazard, action)
    realtime_manager.broadcast_from_sync(
        "hazard.cleared",
        updated.id,
        {
            "id": updated.id,
            "status": updated.status,
            "road_segment_id": updated.road_segment_id,
        },
    )
    return updated
