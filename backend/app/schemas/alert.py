"""Pydantic schemas for emergency alerts management."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

AlertSeverity = Literal["info", "advisory", "warning", "critical"]
AlertCategory = Literal[
    "flood", "evacuation", "shelter", "infrastructure", "weather", "general"
]
AlertStatus = Literal["active", "acknowledged", "resolved"]


class AlertCreate(BaseModel):
    """Request body for issuing a new emergency alert."""

    title: str = Field(..., min_length=1, max_length=160)
    message: str = Field(..., min_length=3, max_length=1000)
    severity: AlertSeverity = "warning"
    category: AlertCategory = "general"
    affected_area: str = Field(default="", max_length=160)
    issued_by: str = Field(default="Demo Operations Center", max_length=120)
    is_demo: bool = True

    @field_validator("title", "message")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace")
        return stripped

    @field_validator("affected_area", "issued_by")
    @classmethod
    def strip_optional_text(cls, value: str) -> str:
        return value.strip()


class AlertUpdate(BaseModel):
    """Request body for updating an existing emergency alert."""

    title: str | None = Field(default=None, min_length=1, max_length=160)
    message: str | None = Field(default=None, min_length=3, max_length=1000)
    severity: AlertSeverity | None = None
    category: AlertCategory | None = None
    affected_area: str | None = Field(default=None, max_length=160)
    status: AlertStatus | None = None

    @field_validator("title", "message")
    @classmethod
    def validate_optional_non_empty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace")
        return stripped

    @field_validator("affected_area")
    @classmethod
    def strip_optional_area(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class AlertResponse(BaseModel):
    """Emergency alert representation returned by API endpoints."""

    id: int
    title: str
    message: str
    severity: AlertSeverity
    category: AlertCategory
    affected_area: str
    status: AlertStatus
    issued_by: str
    is_demo: bool
    created_at: str
    updated_at: str
    resolved_at: str | None = None
