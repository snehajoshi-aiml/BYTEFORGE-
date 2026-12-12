"""REST API endpoints for shelter CRUD and resource management."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.schemas.auth import UserProfile
from app.schemas.shelter import (
    OperationalStatus,
    ShelterCapacityDetail,
    ShelterCapacitySummaryResponse,
    ShelterCapacityUpdate,
    ShelterCreate,
    ShelterResponse,
    ShelterUpdate,
)
from app.services.auth_service import require_roles
from app.services.realtime_manager import realtime_manager
from app.services.shelter_service import (
    ShelterNotFoundError,
    ShelterValidationError,
    create_shelter,
    delete_shelter,
    get_shelter_by_id,
    get_shelter_capacity,
    get_shelter_capacity_summary,
    list_shelters,
    update_shelter,
    update_shelter_capacity,
)

router = APIRouter(prefix="/shelters", tags=["shelters"])


@router.get("", response_model=list[ShelterResponse])
def get_shelters(
    status_filter: OperationalStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
) -> list[ShelterResponse]:
    """List shelters with optional operational status and text filters."""
    return list_shelters(status_filter=status_filter, search=search)


@router.get("/capacity", response_model=ShelterCapacitySummaryResponse)
def get_all_shelter_capacities() -> ShelterCapacitySummaryResponse:
    """Return total, occupied, and available bed counts across all shelters."""
    return get_shelter_capacity_summary()


@router.get("/{shelter_id}/capacity", response_model=ShelterCapacityDetail)
def get_single_shelter_capacity(shelter_id: int) -> ShelterCapacityDetail:
    """Return bed capacity and occupancy metrics for a specific shelter."""
    try:
        return get_shelter_capacity(shelter_id)
    except ShelterNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.patch("/{shelter_id}/capacity", response_model=ShelterCapacityDetail)
@router.put("/{shelter_id}/capacity", response_model=ShelterCapacityDetail)
def modify_shelter_capacity(
    shelter_id: int,
    payload: ShelterCapacityUpdate,
    _: UserProfile | None = Depends(require_roles("shelter_admin", "emergency_coordinator")),
) -> ShelterCapacityDetail:
    """Update shelter bed capacity, occupied beds, or bed delta."""
    try:
        detail = update_shelter_capacity(shelter_id, payload)
        realtime_manager.broadcast_from_sync(
            "shelter.capacity_updated",
            shelter_id,
            detail.model_dump(),
        )
        return detail
    except ShelterNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ShelterValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.get("/{shelter_id}", response_model=ShelterResponse)
def get_shelter(shelter_id: int) -> ShelterResponse:
    """Get full details and resource quantities for a single shelter."""
    try:
        return get_shelter_by_id(shelter_id)
    except ShelterNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("", response_model=ShelterResponse, status_code=status.HTTP_201_CREATED)
def register_shelter(
    payload: ShelterCreate,
    _: UserProfile | None = Depends(require_roles("shelter_admin", "emergency_coordinator")),
) -> ShelterResponse:
    """Create a new shelter and its resource inventory."""
    created = create_shelter(payload)
    realtime_manager.broadcast_from_sync(
        "shelter.created",
        created.id,
        {"id": created.id, "name": created.name, "operational_status": created.operational_status},
    )
    return created


@router.put("/{shelter_id}", response_model=ShelterResponse)
def modify_shelter(
    shelter_id: int,
    payload: ShelterUpdate,
    _: UserProfile | None = Depends(require_roles("shelter_admin", "emergency_coordinator")),
) -> ShelterResponse:
    """Update shelter details, bed occupancy, status, or resource quantities."""
    try:
        updated = update_shelter(shelter_id, payload)
        realtime_manager.broadcast_from_sync(
            "shelter.updated",
            shelter_id,
            {
                "id": updated.id,
                "available_beds": updated.available_beds,
                "operational_status": updated.operational_status,
            },
        )
        return updated
    except ShelterNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ShelterValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.delete("/{shelter_id}")
def remove_shelter(
    shelter_id: int,
    _: UserProfile | None = Depends(require_roles("shelter_admin", "emergency_coordinator")),
) -> dict[str, object]:
    """Delete a shelter and its resource inventory."""
    try:
        delete_shelter(shelter_id)
    except ShelterNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    realtime_manager.broadcast_from_sync("shelter.deleted", shelter_id, {"id": shelter_id})
    return {"status": "deleted", "id": shelter_id}
