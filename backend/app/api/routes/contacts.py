"""REST API endpoints for emergency contacts."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.contact import EmergencyContactResponse
from app.services.contact_service import list_emergency_contacts

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.get("", response_model=list[EmergencyContactResponse])
def get_emergency_contacts() -> list[EmergencyContactResponse]:
    """Return emergency coordination contacts for online display and offline caching."""
    return list_emergency_contacts()
