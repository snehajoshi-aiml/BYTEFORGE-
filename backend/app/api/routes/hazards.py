"""REST API endpoints for hazard reporting and verification workflow."""

from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Query, status

from app.schemas.hazard import (
    HazardActionPayload,
    HazardCreate,
    HazardResponse,
    HazardSeverity,
    HazardStatus,
    HazardType,
)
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
def submit_hazard_report(payload: HazardCreate) -> HazardResponse:
    """Submit a new hazard report; all new reports start in pending status."""
    try:
        return create_hazard(payload)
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
) -> HazardResponse:
    """Verify a pending hazard report."""
    return _execute_transition(hazard_id, verify_hazard, action)


@router.post("/{hazard_id}/reject", response_model=HazardResponse)
def reject_hazard_report(
    hazard_id: int,
    action: HazardActionPayload | None = Body(default=None),
) -> HazardResponse:
    """Reject a pending hazard report."""
    return _execute_transition(hazard_id, reject_hazard, action)


@router.post("/{hazard_id}/clear", response_model=HazardResponse)
def clear_hazard_report(
    hazard_id: int,
    action: HazardActionPayload | None = Body(default=None),
) -> HazardResponse:
    """Mark a verified hazard as cleared."""
    return _execute_transition(hazard_id, clear_hazard, action)
