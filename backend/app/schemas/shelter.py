"""Pydantic schemas for shelter management and resource tracking."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

OperationalStatus = Literal["open", "full", "closed"]


def _clean_facilities(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in values:
        stripped = item.strip()
        if stripped and stripped.lower() not in seen:
            seen.add(stripped.lower())
            cleaned.append(stripped)
    return cleaned


class ShelterResourcesPayload(BaseModel):
    """Supply quantities tracked for a shelter."""

    food_units: int = Field(default=0, ge=0)
    water_liters: int = Field(default=0, ge=0)
    medical_kits: int = Field(default=0, ge=0)


class ShelterResourcesUpdate(BaseModel):
    """Partial update payload for shelter supplies."""

    food_units: int | None = Field(default=None, ge=0)
    water_liters: int | None = Field(default=None, ge=0)
    medical_kits: int | None = Field(default=None, ge=0)


class ShelterResourcesResponse(BaseModel):
    """Persisted resource quantities returned with shelter details."""

    food_units: int
    water_liters: int
    medical_kits: int
    last_updated: str


class ShelterCreate(BaseModel):
    """Request body for registering a new shelter."""

    name: str = Field(..., min_length=1, max_length=150)
    sector: str = Field(default="", max_length=120)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    total_beds: int = Field(..., ge=0)
    occupied_beds: int = Field(default=0, ge=0)
    facilities: list[str] = Field(default_factory=list)
    operational_status: OperationalStatus = "open"
    is_demo: bool = True
    resources: ShelterResourcesPayload = Field(default_factory=ShelterResourcesPayload)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Shelter name cannot be empty or whitespace")
        return stripped

    @field_validator("sector")
    @classmethod
    def validate_sector(cls, value: str) -> str:
        return value.strip()

    @field_validator("latitude", "longitude")
    @classmethod
    def validate_finite_coord(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Coordinate must be a finite number")
        return value

    @field_validator("facilities")
    @classmethod
    def normalize_facilities(cls, value: list[str]) -> list[str]:
        return _clean_facilities(value)

    @model_validator(mode="after")
    def validate_bed_counts(self) -> ShelterCreate:
        if self.occupied_beds > self.total_beds:
            raise ValueError("occupied_beds cannot exceed total_beds")
        return self


class ShelterUpdate(BaseModel):
    """Request body for updating an existing shelter or its resources."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    sector: str | None = Field(default=None, max_length=120)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    total_beds: int | None = Field(default=None, ge=0)
    occupied_beds: int | None = Field(default=None, ge=0)
    facilities: list[str] | None = None
    operational_status: OperationalStatus | None = None
    is_demo: bool | None = None
    resources: ShelterResourcesUpdate | None = None

    @field_validator("name")
    @classmethod
    def validate_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Shelter name cannot be empty or whitespace")
        return stripped

    @field_validator("sector")
    @classmethod
    def validate_optional_sector(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("latitude", "longitude")
    @classmethod
    def validate_optional_coord(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("Coordinate must be a finite number")
        return value

    @field_validator("facilities")
    @classmethod
    def normalize_optional_facilities(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_facilities(value)

    @model_validator(mode="after")
    def validate_partial_bed_counts(self) -> ShelterUpdate:
        if (
            self.total_beds is not None
            and self.occupied_beds is not None
            and self.occupied_beds > self.total_beds
        ):
            raise ValueError("occupied_beds cannot exceed total_beds")
        return self


class ShelterResponse(BaseModel):
    """Shelter representation returned by API endpoints."""

    id: int
    name: str
    sector: str
    latitude: float
    longitude: float
    total_beds: int
    occupied_beds: int
    available_beds: int
    facilities: list[str]
    operational_status: OperationalStatus
    is_demo: bool
    last_updated: str
    resources: ShelterResourcesResponse


class ShelterCapacityUpdate(BaseModel):
    """Update bed capacity, absolute occupancy, or incremental bed delta."""

    total_beds: int | None = Field(default=None, ge=0)
    occupied_beds: int | None = Field(default=None, ge=0)
    bed_delta: int | None = None
    operational_status: OperationalStatus | None = None

    @model_validator(mode="after")
    def validate_capacity_fields(self) -> ShelterCapacityUpdate:
        if self.occupied_beds is not None and self.bed_delta is not None:
            raise ValueError("Provide either occupied_beds or bed_delta, not both")
        if (
            self.total_beds is not None
            and self.occupied_beds is not None
            and self.occupied_beds > self.total_beds
        ):
            raise ValueError("occupied_beds cannot exceed total_beds")
        return self


class ShelterCapacityDetail(BaseModel):
    """Bed capacity snapshot for an individual shelter."""

    shelter_id: int
    name: str
    sector: str
    total_beds: int
    occupied_beds: int
    available_beds: int
    occupancy_rate: float
    operational_status: OperationalStatus
    last_updated: str


class ShelterCapacitySummaryResponse(BaseModel):
    """Aggregated capacity overview across all registered shelters."""

    total_shelters: int
    open_shelters: int
    full_shelters: int
    closed_shelters: int
    total_beds: int
    occupied_beds: int
    available_beds: int
    occupancy_rate: float
    shelters: list[ShelterCapacityDetail]
