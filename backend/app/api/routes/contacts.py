"""REST API endpoints for rescue teams and emergency contacts."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.contact import (
    EmergencyContactCreate,
    EmergencyContactResponse,
    EmergencyContactUpdate,
)
from app.services.contact_service import (
    ContactNotFoundError,
    create_emergency_contact,
    delete_emergency_contact,
    get_emergency_contact_by_id,
    list_emergency_contacts,
    update_emergency_contact,
)

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.get("", response_model=list[EmergencyContactResponse])
def get_emergency_contacts(
    team_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[EmergencyContactResponse]:
    """Return rescue teams and emergency contacts with optional filters."""
    return list_emergency_contacts(team_type=team_type, search=search)


@router.get("/{contact_id}", response_model=EmergencyContactResponse)
def get_contact(contact_id: int) -> EmergencyContactResponse:
    """Get a single emergency contact by ID."""
    try:
        return get_emergency_contact_by_id(contact_id)
    except ContactNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("", response_model=EmergencyContactResponse, status_code=status.HTTP_201_CREATED)
def add_contact(payload: EmergencyContactCreate) -> EmergencyContactResponse:
    """Store a new rescue team or emergency contact."""
    return create_emergency_contact(payload)


@router.put("/{contact_id}", response_model=EmergencyContactResponse)
def modify_contact(
    contact_id: int,
    payload: EmergencyContactUpdate,
) -> EmergencyContactResponse:
    """Update an existing rescue team or emergency contact."""
    try:
        return update_emergency_contact(contact_id, payload)
    except ContactNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.delete("/{contact_id}")
def remove_contact(contact_id: int) -> dict[str, object]:
    """Delete an emergency contact."""
    try:
        delete_emergency_contact(contact_id)
    except ContactNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return {"status": "deleted", "id": contact_id}
