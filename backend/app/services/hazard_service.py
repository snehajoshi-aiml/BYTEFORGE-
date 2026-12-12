"""Database service operations and state-transition rules for hazards."""

from __future__ import annotations

import sqlite3

from app.db.database import get_connection, utc_now_iso
from app.schemas.hazard import (
    HazardActionPayload,
    HazardCreate,
    HazardResponse,
    HazardSeverity,
    HazardStatus,
    HazardType,
)


class HazardNotFoundError(LookupError):
    """Raised when a requested hazard ID does not exist."""


class InvalidHazardTransitionError(ValueError):
    """Raised when a hazard workflow status transition is not permitted."""


class InvalidRoadSegmentError(ValueError):
    """Raised when a hazard references a nonexistent road segment."""


def _validate_road_segment_exists(conn: sqlite3.Connection, segment_id: str | None) -> None:
    if segment_id is None:
        return
    exists = conn.execute(
        "SELECT 1 FROM road_segments WHERE id = ?",
        (segment_id,),
    ).fetchone()
    if exists is None:
        raise InvalidRoadSegmentError(f"Unknown road_segment_id: {segment_id!r}")


_ALLOWED_TRANSITIONS: dict[HazardStatus, tuple[HazardStatus, ...]] = {
    "pending": ("verified", "rejected"),
    "verified": ("cleared",),
    "rejected": (),
    "cleared": (),
}


def is_routing_active(status: HazardStatus) -> bool:
    """Only verified, non-cleared hazards can affect active route calculation."""
    return status == "verified"


def _row_to_hazard_response(row: sqlite3.Row) -> HazardResponse:
    status: HazardStatus = row["status"]
    return HazardResponse(
        id=row["id"],
        title=row["title"],
        hazard_type=row["hazard_type"],
        latitude=row["latitude"],
        longitude=row["longitude"],
        severity=row["severity"],
        description=row["description"],
        reporter_name=row["reporter_name"],
        status=status,
        road_segment_id=row["road_segment_id"],
        client_request_id=row["client_request_id"],
        affects_routing=is_routing_active(status),
        verified_by=row["verified_by"],
        verification_notes=row["verification_notes"],
        verified_at=row["verified_at"],
        is_demo=bool(row["is_demo"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def list_hazards(
    status_filter: HazardStatus | None = None,
    severity_filter: HazardSeverity | None = None,
    hazard_type_filter: HazardType | None = None,
    affects_routing: bool | None = None,
) -> list[HazardResponse]:
    """List hazard reports ordered newest first, with optional filters."""
    clauses: list[str] = []
    params: list[object] = []

    if status_filter is not None:
        clauses.append("status = ?")
        params.append(status_filter)

    if severity_filter is not None:
        clauses.append("severity = ?")
        params.append(severity_filter)

    if hazard_type_filter is not None:
        clauses.append("hazard_type = ?")
        params.append(hazard_type_filter)

    if affects_routing is True:
        clauses.append("status = 'verified'")
    elif affects_routing is False:
        clauses.append("status != 'verified'")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"SELECT * FROM hazards {where_sql} ORDER BY id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_hazard_response(row) for row in rows]


def list_routing_active_hazards() -> list[HazardResponse]:
    """Return strictly verified hazards eligible to affect routing."""
    return list_hazards(affects_routing=True)


def get_hazard_by_id(hazard_id: int) -> HazardResponse:
    """Fetch a single hazard report by ID."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM hazards WHERE id = ?", (hazard_id,)).fetchone()
    if row is None:
        raise HazardNotFoundError(f"Hazard {hazard_id} not found")
    return _row_to_hazard_response(row)


def create_hazard(payload: HazardCreate) -> HazardResponse:
    """Create a new hazard report, always starting in ``pending`` status.

    When ``client_request_id`` matches an existing report, the existing record
    is returned idempotently to prevent duplicate offline-sync submissions.
    """
    now = utc_now_iso()
    with get_connection() as conn:
        if payload.client_request_id is not None:
            existing = conn.execute(
                "SELECT * FROM hazards WHERE client_request_id = ?",
                (payload.client_request_id,),
            ).fetchone()
            if existing is not None:
                return _row_to_hazard_response(existing)

        _validate_road_segment_exists(conn, payload.road_segment_id)
        cursor = conn.execute(
            """
            INSERT INTO hazards (
                title, hazard_type, latitude, longitude, severity,
                description, reporter_name, status, road_segment_id, client_request_id,
                verified_by, verification_notes, verified_at, is_demo, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, NULL, '', NULL, ?, ?, ?)
            """,
            (
                payload.resolved_title(),
                payload.hazard_type,
                payload.latitude,
                payload.longitude,
                payload.severity,
                payload.description,
                payload.reporter_name,
                payload.road_segment_id,
                payload.client_request_id,
                1 if payload.is_demo else 0,
                now,
                now,
            ),
        )
        conn.commit()
        hazard_id = int(cursor.lastrowid)

    return get_hazard_by_id(hazard_id)


def _transition_hazard_status(
    hazard_id: int,
    target_status: HazardStatus,
    action: HazardActionPayload | None = None,
) -> HazardResponse:
    action_data = action or HazardActionPayload()

    with get_connection() as conn:
        row = conn.execute("SELECT * FROM hazards WHERE id = ?", (hazard_id,)).fetchone()
        if row is None:
            raise HazardNotFoundError(f"Hazard {hazard_id} not found")

        current_status: HazardStatus = row["status"]
        allowed = _ALLOWED_TRANSITIONS[current_status]
        if target_status not in allowed:
            raise InvalidHazardTransitionError(
                f"Cannot transition hazard {hazard_id} from '{current_status}' to '{target_status}'"
            )

        now = utc_now_iso()
        verified_by = (
            action_data.reviewer
            if target_status in ("verified", "rejected")
            else (row["verified_by"] or action_data.reviewer)
        )
        verified_at = (
            now
            if target_status in ("verified", "rejected")
            else (row["verified_at"] or now)
        )
        notes = (
            action_data.notes
            if action_data.notes
            else row["verification_notes"]
        )
        next_segment_id = (
            action_data.road_segment_id
            if action_data.road_segment_id is not None
            else row["road_segment_id"]
        )
        _validate_road_segment_exists(conn, next_segment_id)

        conn.execute(
            """
            UPDATE hazards
            SET status = ?,
                road_segment_id = ?,
                verified_by = ?,
                verification_notes = ?,
                verified_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                target_status,
                next_segment_id,
                verified_by,
                notes,
                verified_at,
                now,
                hazard_id,
            ),
        )
        conn.commit()

    updated = get_hazard_by_id(hazard_id)
    if target_status in ("verified", "cleared"):
        from app.services.routing_service import notify_hazard_status_changed

        notify_hazard_status_changed(updated)
    return updated


def verify_hazard(
    hazard_id: int, action: HazardActionPayload | None = None
) -> HazardResponse:
    """Verify a pending hazard report so it becomes active for routing."""
    return _transition_hazard_status(hazard_id, "verified", action)


def reject_hazard(
    hazard_id: int, action: HazardActionPayload | None = None
) -> HazardResponse:
    """Reject a pending hazard report so it cannot affect routing."""
    return _transition_hazard_status(hazard_id, "rejected", action)


def clear_hazard(
    hazard_id: int, action: HazardActionPayload | None = None
) -> HazardResponse:
    """Mark a verified hazard as cleared so it no longer blocks routing."""
    return _transition_hazard_status(hazard_id, "cleared", action)
