"""Pydantic schemas for flood-safe route calculation and synthetic road network."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, field_validator

TravelMode = Literal["walking", "vehicle"]
RoutingAlgorithm = Literal["astar", "dijkstra"]


class RouteCalculateRequest(BaseModel):
    """Request body for calculating a flood-safe route to an open shelter."""

    start_latitude: float = Field(..., ge=-90.0, le=90.0)
    start_longitude: float = Field(..., ge=-180.0, le=180.0)
    required_beds: int | None = Field(default=None, ge=1)
    travel_mode: TravelMode = "vehicle"
    algorithm: RoutingAlgorithm = "astar"

    @field_validator("start_latitude", "start_longitude")
    @classmethod
    def validate_finite_coord(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Coordinate must be a finite number")
        return value


class RoadNodeInfo(BaseModel):
    """Synthetic road junction node."""

    id: str
    name: str
    latitude: float
    longitude: float


class RoadSegmentInfo(BaseModel):
    """Synthetic road edge with live hazard-derived blocked state."""

    id: str
    name: str
    source_node: str
    target_node: str
    source_lat: float
    source_lng: float
    target_lat: float
    target_lng: float
    coordinates: list[list[float]]
    distance_km: float
    walking_cost: float
    vehicle_cost: float
    road_condition: str
    blocked: bool
    blocking_hazard_ids: list[int]
    blocking_hazard_titles: list[str]


class RoadNetworkResponse(BaseModel):
    """Complete synthetic road network with current blocked states."""

    is_demo: bool = True
    nodes: list[RoadNodeInfo]
    segments: list[RoadSegmentInfo]


class RouteSelectedShelter(BaseModel):
    """Target shelter summary returned with a calculated route."""

    id: int
    name: str
    sector: str
    latitude: float
    longitude: float
    total_beds: int
    occupied_beds: int
    available_beds: int
    operational_status: str
    facilities: list[str]


class RouteSegmentStep(BaseModel):
    """Individual road segment traversed in a calculated route."""

    segment_id: str
    name: str
    source_node: str
    target_node: str
    distance_km: float
    travel_cost: float
    road_condition: str


class RouteCalculationResponse(BaseModel):
    """Calculated flood-safe route from starting coordinates to best reachable shelter."""

    route_id: str
    algorithm: RoutingAlgorithm
    travel_mode: TravelMode
    start_coordinates: list[float]
    snapped_start_node: str
    snapped_goal_node: str
    selected_shelter: RouteSelectedShelter
    route_coordinates: list[list[float]]
    node_path: list[str]
    used_segment_ids: list[str]
    segments: list[RouteSegmentStep]
    distance_km: float
    estimated_travel_cost: float
    cost_unit: str = "minutes"
    active_blocking_hazard_ids: list[int]
    blocked_segment_ids: list[str]
    recalculated_from_hazard_change: bool = False
    last_recalculated_at: str
    is_demo: bool = True
