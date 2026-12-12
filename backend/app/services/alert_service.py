"""SQLite CRUD and lifecycle management for emergency alerts."""

from __future__ import annotations

import sqlite3

from app.db.database import get_connection, utc_now_iso
from app.schemas.alert import (
    AlertCategory,
    AlertCreate,
    AlertResponse,
    AlertSeverity,
    AlertStatus,
    AlertUpdate,
)


class AlertNotFoundError(LookupError):
    """Raised when an emergency alert ID does not exist."""


def _row_to_alert_response(row: sqlite3.Row) -> AlertResponse:
    return AlertResponse(
        id=row["id"],
        title=row["title"],
        message=row["message"],
        severity=row["severity"],
        category=row["category"],
        affected_area=row["affected_area"],
        status=row["status"],
        issued_by=row["issued_by"],
        is_demo=bool(row["is_demo"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        resolved_at=row["resolved_at"],
    )


def list_alerts(
    status_filter: AlertStatus | None = None,
    severity_filter: AlertSeverity | None = None,
    category_filter: AlertCategory | None = None,
) -> list[AlertResponse]:
    """List emergency alerts ordered newest first, with optional filters."""
    clauses: list[str] = []
    params: list[object] = []

    if status_filter is not None:
        clauses.append("status = ?")
        params.append(status_filter)
    if severity_filter is not None:
        clauses.append("severity = ?")
        params.append(severity_filter)
    if category_filter is not None:
        clauses.append("category = ?")
        params.append(category_filter)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"SELECT * FROM emergency_alerts {where_sql} ORDER BY id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_alert_response(row) for row in rows]


def get_alert_by_id(alert_id: int) -> AlertResponse:
    """Fetch a single emergency alert by ID."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM emergency_alerts WHERE id = ?", (alert_id,)
        ).fetchone()
    if row is None:
        raise AlertNotFoundError(f"Alert {alert_id} not found")
    return _row_to_alert_response(row)


def create_alert(payload: AlertCreate) -> AlertResponse:
    """Create a new active emergency alert."""
    now = utc_now_iso()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO emergency_alerts (
                title, message, severity, category, affected_area,
                status, issued_by, is_demo, created_at, updated_at, resolved_at
            )
            VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, NULL)
            """,
            (
                payload.title,
                payload.message,
                payload.severity,
                payload.category,
                payload.affected_area,
                payload.issued_by or "Demo Operations Center",
                1 if payload.is_demo else 0,
                now,
                now,
            ),
        )
        conn.commit()
        alert_id = int(cursor.lastrowid)
    return get_alert_by_id(alert_id)


def update_alert(alert_id: int, payload: AlertUpdate) -> AlertResponse:
    """Update emergency alert fields or status."""
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT * FROM emergency_alerts WHERE id = ?", (alert_id,)
        ).fetchone()
        if existing is None:
            raise AlertNotFoundError(f"Alert {alert_id} not found")

        new_status = payload.status if payload.status is not None else existing["status"]
        now = utc_now_iso()
        resolved_at = (
            now
            if new_status == "resolved" and existing["resolved_at"] is None
            else (None if new_status != "resolved" else existing["resolved_at"])
        )

        conn.execute(
            """
            UPDATE emergency_alerts
            SET title = ?,
                message = ?,
                severity = ?,
                category = ?,
                affected_area = ?,
                status = ?,
                updated_at = ?,
                resolved_at = ?
            WHERE id = ?
            """,
            (
                payload.title if payload.title is not None else existing["title"],
                payload.message if payload.message is not None else existing["message"],
                payload.severity if payload.severity is not None else existing["severity"],
                payload.category if payload.category is not None else existing["category"],
                (
                    payload.affected_area
                    if payload.affected_area is not None
                    else existing["affected_area"]
                ),
                new_status,
                now,
                resolved_at,
                alert_id,
            ),
        )
        conn.commit()
    return get_alert_by_id(alert_id)


def acknowledge_alert(alert_id: int) -> AlertResponse:
    """Mark an emergency alert as acknowledged."""
    return update_alert(alert_id, AlertUpdate(status="acknowledged"))


def resolve_alert(alert_id: int) -> AlertResponse:
    """Mark an emergency alert as resolved."""
    return update_alert(alert_id, AlertUpdate(status="resolved"))


def delete_alert(alert_id: int) -> None:
    """Delete an emergency alert."""
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM emergency_alerts WHERE id = ?", (alert_id,)
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise AlertNotFoundError(f"Alert {alert_id} not found")
