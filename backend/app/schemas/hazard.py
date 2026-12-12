"""Pydantic schemas for hazard reporting and verification workflows."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, field_validator

HazardType = Literal[
    "flooded_road",
    "waterlogged_street",
    "blocked_bridge",
    "power_line",
    "damaged_road",
    "other_obstruction",
]
HazardSeverity = Literal["low", "medium", "high", "critical"]
HazardStatus = Literal["pending", "verified", "rejected", "cleared"]

_HAZARD_TYPE_ALIASES = {
    "flooded_road": "flooded_road",
    "flooded road": "flooded_road",
    "waterlogged_street": "waterlogged_street",
    "waterlogged street": "waterlogged_street",
    "blocked_bridge": "blocked_bridge",
    "blocked bridge": "blocked_bridge",
    "power_line": "power_line",
    "power line": "power_line",
    "downed_power_line": "power_line",
    "downed power line": "power_line",
    "damaged_road": "damaged_road",
    "damaged road": "damaged_road",
    "other_obstruction": "other_obstruction",
    "other obstruction": "other_obstruction",
}

_HAZARD_TYPE_TITLES = {
    "flooded_road": "Flooded Road Report",
    "waterlogged_street": "Waterlogged Street Report",
    "blocked_bridge": "Blocked Bridge Report",
    "power_line": "Downed Power Line Report",
    "damaged_road": "Damaged Road Report",
    "other_obstruction": "Emergency Obstruction Report",
}


class HazardCreate(BaseModel):
    """Request payload for submitting a new citizen or operator hazard report.

    New reports always enter the workflow as ``pending`` regardless of input.
    """

    title: str = Field(default="", max_length=160)
    hazard_type: HazardType
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    severity: HazardSeverity
    description: str = Field(..., min_length=3, max_length=1000)
    reporter_name: str = Field(default="Anonymous", max_length=120)
    road_segment_id: str | None = Field(default=None, max_length=64)
    client_request_id: str | None = Field(default=None, max_length=128)
    is_demo: bool = True

    @field_validator("hazard_type", mode="before")
    @classmethod
    def normalize_hazard_type(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("hazard_type must be a string")
        normalized = _HAZARD_TYPE_ALIASES.get(value.strip().lower().replace("-", "_"))
        if normalized is None:
            raise ValueError(
                "hazard_type must be one of: flooded_road, blocked_bridge, power_line"
            )
        return normalized

    @field_validator("severity", mode="before")
    @classmethod
    def normalize_severity(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("severity must be a string")
        cleaned = value.strip().lower()
        if cleaned not in ("low", "medium", "high", "critical"):
            raise ValueError("severity must be one of: low, medium, high, critical")
        return cleaned

    @field_validator("latitude", "longitude")
    @classmethod
    def validate_finite_coord(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Coordinate must be a finite number")
        return value

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 3:
            raise ValueError("Description must contain at least 3 non-whitespace characters")
        return stripped

    @field_validator("reporter_name")
    @classmethod
    def normalize_reporter_name(cls, value: str) -> str:
        stripped = value.strip()
        return stripped if stripped else "Anonymous"

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        return value.strip()

    @field_validator("road_segment_id", "client_request_id")
    @classmethod
    def strip_optional_identifier(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    def resolved_title(self) -> str:
        """Return explicit title or a default summary based on hazard type."""
        if self.title:
            return self.title
        return _HAZARD_TYPE_TITLES[self.hazard_type]


class HazardActionPayload(BaseModel):
    """Optional reviewer metadata supplied when verifying, rejecting, or clearing a hazard."""

    reviewer: str = Field(default="Demo Coordinator", max_length=120)
    notes: str = Field(default="", max_length=500)
    road_segment_id: str | None = Field(default=None, max_length=64)

    @field_validator("reviewer")
    @classmethod
    def normalize_reviewer(cls, value: str) -> str:
        stripped = value.strip()
        return stripped if stripped else "Demo Coordinator"

    @field_validator("notes")
    @classmethod
    def strip_notes(cls, value: str) -> str:
        return value.strip()

    @field_validator("road_segment_id")
    @classmethod
    def strip_action_segment_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None


class HazardResponse(BaseModel):
    """Hazard record returned by API endpoints."""

    id: int
    title: str
    hazard_type: HazardType
    latitude: float
    longitude: float
    severity: HazardSeverity
    description: str
    reporter_name: str
    status: HazardStatus
    road_segment_id: str | None = None
    client_request_id: str | None = None
    affects_routing: bool
    verified_by: str | None
    verification_notes: str
    verified_at: str | None
    is_demo: bool
    created_at: str
    updated_at: str
