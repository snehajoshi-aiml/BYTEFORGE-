"""REST API endpoints for SOS rescue requests and volunteer dispatch."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.auth import UserProfile
from app.schemas.sos import (
    SosCreateRequest,
    SosResponse,
    SosStatusUpdate,
    VolunteerAssignRequest,
    VolunteerResponse,
    VolunteerTaskStatusUpdate,
)
from app.services.auth_service import require_roles
from app.services.realtime_manager import realtime_manager
from app.services.sos_service import (
    SosNotFoundError,
    VolunteerConflictError,
    assign_volunteer_to_sos,
    create_sos_request,
    list_sos_requests,
    list_volunteers,
    update_sos_status,
    update_volunteer_task_status,
)

sos_router = APIRouter(prefix="/sos", tags=["sos"])
volunteers_router = APIRouter(prefix="/volunteers", tags=["volunteers"])


@sos_router.get("", response_model=list[SosResponse])
def get_sos_requests() -> list[SosResponse]:
    return list_sos_requests()


@sos_router.post("", response_model=SosResponse, status_code=status.HTTP_201_CREATED)
def submit_sos_request(
    payload: SosCreateRequest,
    user: UserProfile | None = Depends(
        require_roles(
            "citizen",
            "emergency_coordinator",
            "shelter_admin",
            "rescue_volunteer",
        )
    ),
) -> SosResponse:
    created = create_sos_request(payload, reporter_user_id=user.id if user else None)
    realtime_manager.broadcast_from_sync(
        "sos.created",
        created.id,
        {"id": created.id, "urgency": created.urgency, "people_count": created.people_count},
        allowed_roles=("emergency_coordinator", "rescue_volunteer"),
    )
    return created


@sos_router.patch("/{sos_id}/status", response_model=SosResponse)
def change_sos_status(
    sos_id: int,
    payload: SosStatusUpdate,
    _: UserProfile | None = Depends(
        require_roles("emergency_coordinator", "rescue_volunteer")
    ),
) -> SosResponse:
    try:
        updated = update_sos_status(sos_id, payload.status)
    except SosNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    realtime_manager.broadcast_from_sync(
        "sos.updated",
        updated.id,
        {"id": updated.id, "status": updated.status},
    )
    return updated


@volunteers_router.get("", response_model=list[VolunteerResponse])
def get_volunteers() -> list[VolunteerResponse]:
    return list_volunteers()


@volunteers_router.post("/assign", response_model=VolunteerResponse)
def assign_volunteer(
    payload: VolunteerAssignRequest,
    _: UserProfile | None = Depends(require_roles("emergency_coordinator")),
) -> VolunteerResponse:
    try:
        updated = assign_volunteer_to_sos(payload.volunteer_id, payload.sos_id)
    except SosNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except VolunteerConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    realtime_manager.broadcast_from_sync(
        "volunteer.assigned",
        updated.id,
        {"volunteer_id": updated.id, "sos_id": payload.sos_id},
    )
    return updated


@volunteers_router.patch("/{volunteer_id}/task-status", response_model=VolunteerResponse)
def change_volunteer_task_status(
    volunteer_id: int,
    payload: VolunteerTaskStatusUpdate,
    _: UserProfile | None = Depends(
        require_roles("rescue_volunteer", "emergency_coordinator")
    ),
) -> VolunteerResponse:
    try:
        updated = update_volunteer_task_status(volunteer_id, payload.task_status)
    except SosNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    realtime_manager.broadcast_from_sync(
        "volunteer.task_updated",
        updated.id,
        {"volunteer_id": updated.id, "task_status": updated.task_status},
    )
    return updated
