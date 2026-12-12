"""Aggregation service for dashboard operational statistics."""

from __future__ import annotations

from app.db.database import utc_now_iso
from app.schemas.dashboard import (
    AlertStatsSummary,
    ContactStatsSummary,
    DashboardStatsResponse,
    HazardStatsSummary,
    RoadStatsSummary,
    ShelterStatsSummary,
)
from app.services.alert_service import list_alerts
from app.services.contact_service import list_emergency_contacts
from app.services.hazard_service import list_hazards
from app.services.routing_service import get_road_network
from app.services.shelter_service import list_shelters


def get_dashboard_statistics() -> DashboardStatsResponse:
    """Compute live operational summaries from SQLite-backed services."""
    shelters = list_shelters()
    hazards = list_hazards()
    network = get_road_network()
    alerts = list_alerts()
    contacts = list_emergency_contacts()

    total_beds = sum(s.total_beds for s in shelters)
    occupied_beds = sum(s.occupied_beds for s in shelters)
    available_beds = sum(s.available_beds for s in shelters)
    occupancy_rate = round((occupied_beds / total_beds) * 100.0, 2) if total_beds > 0 else 0.0

    by_severity = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    by_type = {
        "flooded_road": 0,
        "waterlogged_street": 0,
        "blocked_bridge": 0,
        "power_line": 0,
        "damaged_road": 0,
        "other_obstruction": 0,
    }
    for h in hazards:
        by_severity[h.severity] = by_severity.get(h.severity, 0) + 1
        by_type[h.hazard_type] = by_type.get(h.hazard_type, 0) + 1

    blocked_segments = sum(1 for seg in network.segments if seg.blocked)
    accessible_segments = len(network.segments) - blocked_segments

    return DashboardStatsResponse(
        shelters=ShelterStatsSummary(
            total=len(shelters),
            open=sum(1 for s in shelters if s.operational_status == "open"),
            full=sum(1 for s in shelters if s.operational_status == "full"),
            closed=sum(1 for s in shelters if s.operational_status == "closed"),
            total_beds=total_beds,
            occupied_beds=occupied_beds,
            available_beds=available_beds,
            occupancy_rate=occupancy_rate,
            total_food_units=sum(s.resources.food_units for s in shelters),
            total_water_liters=sum(s.resources.water_liters for s in shelters),
            total_medical_kits=sum(s.resources.medical_kits for s in shelters),
        ),
        hazards=HazardStatsSummary(
            total=len(hazards),
            pending=sum(1 for h in hazards if h.status == "pending"),
            verified=sum(1 for h in hazards if h.status == "verified"),
            rejected=sum(1 for h in hazards if h.status == "rejected"),
            cleared=sum(1 for h in hazards if h.status == "cleared"),
            active_routing_blocks=sum(
                1 for h in hazards if h.affects_routing and h.road_segment_id is not None
            ),
            by_severity=by_severity,
            by_type=by_type,
        ),
        roads=RoadStatsSummary(
            total_nodes=len(network.nodes),
            total_segments=len(network.segments),
            accessible_segments=accessible_segments,
            blocked_segments=blocked_segments,
        ),
        alerts=AlertStatsSummary(
            total=len(alerts),
            active=sum(1 for a in alerts if a.status == "active"),
            acknowledged=sum(1 for a in alerts if a.status == "acknowledged"),
            resolved=sum(1 for a in alerts if a.status == "resolved"),
            critical_active=sum(
                1 for a in alerts if a.status == "active" and a.severity == "critical"
            ),
        ),
        contacts=ContactStatsSummary(total=len(contacts)),
        generated_at=utc_now_iso(),
        is_demo=True,
    )
