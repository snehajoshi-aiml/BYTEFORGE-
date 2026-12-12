"""Pydantic schemas for rescue teams and emergency coordination contacts."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class EmergencyContactCreate(BaseModel):
    """Request body for storing a rescue team or emergency contact."""

    agency_name: str = Field(..., min_length=1, max_length=150)
    role: str = Field(..., min_length=1, max_length=150)
    team_type: str = Field(default="coordination", min_length=1, max_length=64)
    phone: str = Field(..., min_length=3, max_length=64)
    channel: str = Field(default="", max_length=120)
    location: str = Field(default="", max_length=150)
    availability: str = Field(default="24/7", min_length=1, max_length=120)
    is_demo: bool = True

    @field_validator("agency_name", "role", "team_type", "phone", "availability")
    @classmethod
    def validate_required_fields(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace")
        return stripped

    @field_validator("channel", "location")
    @classmethod
    def strip_optional_fields(cls, value: str) -> str:
        return value.strip()


class EmergencyContactUpdate(BaseModel):
    """Request body for updating an existing emergency contact."""

    agency_name: str | None = Field(default=None, min_length=1, max_length=150)
    role: str | None = Field(default=None, min_length=1, max_length=150)
    team_type: str | None = Field(default=None, min_length=1, max_length=64)
    phone: str | None = Field(default=None, min_length=3, max_length=64)
    channel: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=150)
    availability: str | None = Field(default=None, min_length=1, max_length=120)

    @field_validator("agency_name", "role", "team_type", "phone", "availability")
    @classmethod
    def validate_optional_non_empty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace")
        return stripped

    @field_validator("channel", "location")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class EmergencyContactResponse(BaseModel):
    """Emergency coordination contact entry."""

    id: int
    agency_name: str
    role: str
    team_type: str = "coordination"
    phone: str
    channel: str
    location: str = ""
    availability: str
    is_demo: bool = True
