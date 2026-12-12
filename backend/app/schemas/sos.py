"""Pydantic schemas for SOS rescue requests and volunteer dispatch."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, field_validator

SosUrgency = Literal["low", "medium", "high", "critical"]
SosStatus = Literal["open", "assigned", "in_progress", "rescued", "cancelled"]
VolunteerAvailability = Literal["available", "assigned", "off_duty"]
VolunteerTaskStatus = Literal["idle", "dispatched", "en_route", "on_site", "completed"]


class SosCreateRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    people_count: int = Field(..., ge=1, le=500)
    urgency: SosUrgency = "high"
    medical_needs: str = Field(default="", max_length=300)
    contact_info: str = Field(..., min_length=3, max_length=120)
    description: str = Field(default="", max_length=600)

    @field_validator("latitude", "longitude")
    @classmethod
    def check_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Coordinate must be finite")
        return value

    @field_validator("contact_info")
    @classmethod
    def check_contact(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 3:
            raise ValueError("Contact info must be at least 3 characters")
        return stripped


class SosStatusUpdate(BaseModel):
    status: SosStatus


class SosResponse(BaseModel):
    id: int
    latitude: float
    longitude: float
    people_count: int
    urgency: SosUrgency
    medical_needs: str
    contact_info: str
    description: str
    status: SosStatus
    reporter_user_id: int | None
    assigned_volunteer_id: int | None
    is_demo: bool
    created_at: str
    updated_at: str


class VolunteerAssignRequest(BaseModel):
    volunteer_id: int = Field(..., ge=1)
    sos_id: int = Field(..., ge=1)


class VolunteerTaskStatusUpdate(BaseModel):
    task_status: VolunteerTaskStatus


class VolunteerResponse(BaseModel):
    id: int
    name: str
    skills: str
    latitude: float
    longitude: float
    availability: VolunteerAvailability
    current_sos_id: int | None
    task_status: VolunteerTaskStatus
    is_demo: bool
    updated_at: str
