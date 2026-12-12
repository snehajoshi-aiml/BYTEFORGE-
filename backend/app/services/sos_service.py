"""SQLite services for SOS rescue requests and volunteer dispatch."""

from __future__ import annotations

import sqlite3

from app.db.database import get_connection, utc_now_iso
from app.schemas.sos import (
    SosCreateRequest,
    SosResponse,
    SosStatus,
    VolunteerResponse,
    VolunteerTaskStatus,
)


class SosNotFoundError(LookupError):
    pass


class VolunteerConflictError(ValueError):
    pass


def _row_to_sos(row: sqlite3.Row) -> SosResponse:
    return SosResponse(
        id=row["id"],
        latitude=row["latitude"],
        longitude=row["longitude"],
        people_count=row["people_count"],
        urgency=row["urgency"],
        medical_needs=row["medical_needs"],
        contact_info=row["contact_info"],
        description=row["description"],
        status=row["status"],
        reporter_user_id=row["reporter_user_id"],
        assigned_volunteer_id=row["assigned_volunteer_id"],
        is_demo=bool(row["is_demo"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _row_to_volunteer(row: sqlite3.Row) -> VolunteerResponse:
    return VolunteerResponse(
        id=row["id"],
        name=row["name"],
        skills=row["skills"],
        latitude=row["latitude"],
        longitude=row["longitude"],
        availability=row["availability"],
        current_sos_id=row["current_sos_id"],
        task_status=row["task_status"],
        is_demo=bool(row["is_demo"]),
        updated_at=row["updated_at"],
    )


def list_sos_requests() -> list[SosResponse]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM sos_requests ORDER BY id DESC").fetchall()
    return [_row_to_sos(r) for r in rows]


def create_sos_request(
    payload: SosCreateRequest,
    *,
    reporter_user_id: int | None = None,
) -> SosResponse:
    now = utc_now_iso()
    with get_connection() as conn:
        # Prevent duplicate open SOS requests with identical contact + coordinates
        dup = conn.execute(
            """
            SELECT * FROM sos_requests
            WHERE status = 'open'
              AND contact_info = ?
              AND ABS(latitude - ?) < 0.0001
              AND ABS(longitude - ?) < 0.0001
            """,
            (payload.contact_info, payload.latitude, payload.longitude),
        ).fetchone()
        if dup is not None:
            return _row_to_sos(dup)

        cursor = conn.execute(
            """
            INSERT INTO sos_requests (
                latitude, longitude, people_count, urgency, medical_needs,
                contact_info, description, status, reporter_user_id,
                assigned_volunteer_id, is_demo, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, NULL, 1, ?, ?)
            """,
            (
                payload.latitude,
                payload.longitude,
                payload.people_count,
                payload.urgency,
                payload.medical_needs.strip(),
                payload.contact_info,
                payload.description.strip(),
                reporter_user_id,
                now,
                now,
            ),
        )
        conn.commit()
        sos_id = int(cursor.lastrowid)
        row = conn.execute("SELECT * FROM sos_requests WHERE id = ?", (sos_id,)).fetchone()
    return _row_to_sos(row)


def update_sos_status(sos_id: int, status: SosStatus) -> SosResponse:
    now = utc_now_iso()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM sos_requests WHERE id = ?", (sos_id,)).fetchone()
        if row is None:
            raise SosNotFoundError(f"SOS request {sos_id} not found")
        conn.execute(
            "UPDATE sos_requests SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, sos_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM sos_requests WHERE id = ?", (sos_id,)).fetchone()
    return _row_to_sos(updated)


def list_volunteers() -> list[VolunteerResponse]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM volunteers ORDER BY id ASC").fetchall()
    return [_row_to_volunteer(r) for r in rows]


def assign_volunteer_to_sos(volunteer_id: int, sos_id: int) -> VolunteerResponse:
    now = utc_now_iso()
    with get_connection() as conn:
        vol = conn.execute("SELECT * FROM volunteers WHERE id = ?", (volunteer_id,)).fetchone()
        if vol is None:
            raise SosNotFoundError(f"Volunteer {volunteer_id} not found")
        if vol["availability"] != "available":
            raise VolunteerConflictError(
                f"Volunteer {volunteer_id} is currently {vol['availability']}"
            )

        sos = conn.execute("SELECT * FROM sos_requests WHERE id = ?", (sos_id,)).fetchone()
        if sos is None:
            raise SosNotFoundError(f"SOS request {sos_id} not found")
        if sos["status"] not in ("open",):
            raise VolunteerConflictError(
                f"SOS request {sos_id} is already {sos['status']}"
            )

        conn.execute(
            """
            UPDATE volunteers
            SET availability = 'assigned', current_sos_id = ?, task_status = 'dispatched', updated_at = ?
            WHERE id = ?
            """,
            (sos_id, now, volunteer_id),
        )
        conn.execute(
            """
            UPDATE sos_requests
            SET status = 'assigned', assigned_volunteer_id = ?, updated_at = ?
            WHERE id = ?
            """,
            (volunteer_id, now, sos_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM volunteers WHERE id = ?", (volunteer_id,)).fetchone()
    return _row_to_volunteer(updated)


def update_volunteer_task_status(
    volunteer_id: int,
    task_status: VolunteerTaskStatus,
) -> VolunteerResponse:
    now = utc_now_iso()
    with get_connection() as conn:
        vol = conn.execute("SELECT * FROM volunteers WHERE id = ?", (volunteer_id,)).fetchone()
        if vol is None:
            raise SosNotFoundError(f"Volunteer {volunteer_id} not found")

        sos_id = vol["current_sos_id"]
        if task_status == "completed":
            conn.execute(
                """
                UPDATE volunteers
                SET availability = 'available', current_sos_id = NULL, task_status = 'completed', updated_at = ?
                WHERE id = ?
                """,
                (now, volunteer_id),
            )
            if sos_id is not None:
                conn.execute(
                    "UPDATE sos_requests SET status = 'rescued', updated_at = ? WHERE id = ?",
                    (now, sos_id),
                )
        else:
            conn.execute(
                "UPDATE volunteers SET task_status = ?, updated_at = ? WHERE id = ?",
                (task_status, now, volunteer_id),
            )
            if sos_id is not None and task_status in ("en_route", "on_site"):
                conn.execute(
                    "UPDATE sos_requests SET status = 'in_progress', updated_at = ? WHERE id = ?",
                    (now, sos_id),
                )

        conn.commit()
        updated = conn.execute("SELECT * FROM volunteers WHERE id = ?", (volunteer_id,)).fetchone()
    return _row_to_volunteer(updated)
