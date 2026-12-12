"""Database queries for emergency coordination contacts."""

from __future__ import annotations

from app.db.database import get_connection
from app.schemas.contact import EmergencyContactResponse


def list_emergency_contacts() -> list[EmergencyContactResponse]:
    """Return all emergency coordination contacts ordered by ID."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM emergency_contacts ORDER BY id ASC"
        ).fetchall()

    return [
        EmergencyContactResponse(
            id=row["id"],
            agency_name=row["agency_name"],
            role=row["role"],
            phone=row["phone"],
            channel=row["channel"],
            availability=row["availability"],
            is_demo=bool(row["is_demo"]),
        )
        for row in rows
    ]
