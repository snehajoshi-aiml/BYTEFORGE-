"""Pydantic schemas for aggregated dashboard statistics."""

from __future__ import annotations

from pydantic import BaseModel


class ShelterStatsSummary(BaseModel):
    total: int
    open: int
    full: int
    closed: int
    total_beds: int
    occupied_beds: int
    available_beds: int
    occupancy_rate: float
    total_food_units: int
    total_water_liters: int
    total_medical_kits: int


class HazardStatsSummary(BaseModel):
    total: int
    pending: int
    verified: int
    rejected: int
    cleared: int
    active_routing_blocks: int
    by_severity: dict[str, int]
    by_type: dict[str, int]


class RoadStatsSummary(BaseModel):
    total_nodes: int
    total_segments: int
    accessible_segments: int
    blocked_segments: int


class AlertStatsSummary(BaseModel):
    total: int
    active: int
    acknowledged: int
    resolved: int
    critical_active: int


class ContactStatsSummary(BaseModel):
    total: int


class DashboardStatsResponse(BaseModel):
    """Aggregated operational summary across shelters, hazards, roads, alerts, and contacts."""

    shelters: ShelterStatsSummary
    hazards: HazardStatsSummary
    roads: RoadStatsSummary
    alerts: AlertStatsSummary
    contacts: ContactStatsSummary
    generated_at: str
    is_demo: bool = True
