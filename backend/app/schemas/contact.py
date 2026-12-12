"""Pydantic schemas for emergency coordination contacts."""

from __future__ import annotations

from pydantic import BaseModel


class EmergencyContactResponse(BaseModel):
    """Emergency coordination contact entry."""

    id: int
    agency_name: str
    role: str
    phone: str
    channel: str
    availability: str
    is_demo: bool = True
