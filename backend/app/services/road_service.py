"""CRUD and accessibility management for synthetic road nodes and segments."""

from __future__ import annotations

from app.db.database import get_connection, haversine_km
from app.schemas.route import (
    RoadAccessibilityUpdate,
    RoadNodeCreate,
    RoadNodeInfo,
    RoadSegmentCreate,
    RoadSegmentInfo,
)
from app.services.routing_service import get_road_network


class RoadNotFoundError(LookupError):
    """Raised when a road node or segment ID does not exist."""


class RoadConflictError(ValueError):
    """Raised when a road operation conflicts with an existing ID or active hazard."""


def list_road_nodes() -> list[RoadNodeInfo]:
    """Return all synthetic road junction nodes."""
    return get_road_network().nodes


def create_road_node(payload: RoadNodeCreate) -> RoadNodeInfo:
    """Store a new road junction node in SQLite."""
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT 1 FROM road_nodes WHERE id = ?", (payload.id,)
        ).fetchone()
        if existing is not None:
            raise RoadConflictError(f"Road node {payload.id!r} already exists")

        conn.execute(
            """
            INSERT INTO road_nodes (id, name, latitude, longitude, is_demo)
            VALUES (?, ?, ?, ?, 1)
            """,
            (payload.id, payload.name, payload.latitude, payload.longitude),
        )
        conn.commit()

    return RoadNodeInfo(
        id=payload.id,
        name=payload.name,
        latitude=payload.latitude,
        longitude=payload.longitude,
    )


def list_road_segments(accessible: bool | None = None) -> list[RoadSegmentInfo]:
    """List road segments, optionally filtered by accessibility."""
    segments = get_road_network().segments
    if accessible is None:
        return segments
    return [seg for seg in segments if seg.accessible is accessible]


def get_road_segment(segment_id: str) -> RoadSegmentInfo:
    """Return a single road segment with live hazard-blocked status."""
    for seg in get_road_network().segments:
        if seg.id == segment_id:
            return seg
    raise RoadNotFoundError(f"Road segment {segment_id!r} not found")


def create_road_segment(payload: RoadSegmentCreate) -> RoadSegmentInfo:
    """Store a new road connection between two existing nodes."""
    with get_connection() as conn:
        if (
            conn.execute(
                "SELECT 1 FROM road_segments WHERE id = ?", (payload.id,)
            ).fetchone()
            is not None
        ):
            raise RoadConflictError(f"Road segment {payload.id!r} already exists")

        src = conn.execute(
            "SELECT latitude, longitude FROM road_nodes WHERE id = ?",
            (payload.source_node,),
        ).fetchone()
        if src is None:
            raise RoadNotFoundError(f"Source node {payload.source_node!r} not found")

        dst = conn.execute(
            "SELECT latitude, longitude FROM road_nodes WHERE id = ?",
            (payload.target_node,),
        ).fetchone()
        if dst is None:
            raise RoadNotFoundError(f"Target node {payload.target_node!r} not found")

        distance_km = payload.distance_km
        if distance_km is None:
            distance_km = round(
                max(
                    0.05,
                    haversine_km(
                        src["latitude"],
                        src["longitude"],
                        dst["latitude"],
                        dst["longitude"],
                    ),
                ),
                4,
            )

        conn.execute(
            """
            INSERT INTO road_segments (
                id, name, source_node, target_node,
                distance_km, road_condition, base_blocked, is_demo
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                payload.id,
                payload.name,
                payload.source_node,
                payload.target_node,
                distance_km,
                payload.road_condition,
                0 if payload.accessible else 1,
            ),
        )
        conn.commit()

    return get_road_segment(payload.id)


def update_road_accessibility(
    segment_id: str,
    payload: RoadAccessibilityUpdate,
) -> RoadSegmentInfo:
    """Update road accessibility, condition, or distance."""
    current = get_road_segment(segment_id)

    if payload.accessible is True and current.blocking_hazard_ids:
        raise RoadConflictError(
            f"Cannot mark {segment_id} accessible while verified hazard(s) "
            f"{current.blocking_hazard_ids} remain active; clear the hazard(s) first."
        )

    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM road_segments WHERE id = ?", (segment_id,)
        ).fetchone()
        new_base_blocked = (
            (0 if payload.accessible else 1)
            if payload.accessible is not None
            else row["base_blocked"]
        )
        new_condition = (
            payload.road_condition
            if payload.road_condition is not None
            else row["road_condition"]
        )
        new_distance = (
            payload.distance_km
            if payload.distance_km is not None
            else row["distance_km"]
        )

        conn.execute(
            """
            UPDATE road_segments
            SET base_blocked = ?, road_condition = ?, distance_km = ?
            WHERE id = ?
            """,
            (new_base_blocked, new_condition, new_distance, segment_id),
        )
        conn.commit()

    return get_road_segment(segment_id)


def delete_road_segment(segment_id: str) -> None:
    """Delete a road segment if no active verified hazards block it."""
    current = get_road_segment(segment_id)
    if current.blocking_hazard_ids:
        raise RoadConflictError(
            f"Cannot delete {segment_id} while verified hazard(s) "
            f"{current.blocking_hazard_ids} are linked to it."
        )

    with get_connection() as conn:
        conn.execute(
            "UPDATE hazards SET road_segment_id = NULL WHERE road_segment_id = ?",
            (segment_id,),
        )
        conn.execute("DELETE FROM road_segments WHERE id = ?", (segment_id,))
        conn.commit()
