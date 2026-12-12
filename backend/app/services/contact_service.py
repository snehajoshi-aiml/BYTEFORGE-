"""Database CRUD operations for rescue teams and emergency coordination contacts."""

from __future__ import annotations

import sqlite3

from app.db.database import get_connection
from app.schemas.contact import (
    EmergencyContactCreate,
    EmergencyContactResponse,
    EmergencyContactUpdate,
)


class ContactNotFoundError(LookupError):
    """Raised when a requested contact ID does not exist."""


def _row_to_contact_response(row: sqlite3.Row) -> EmergencyContactResponse:
    return EmergencyContactResponse(
        id=row["id"],
        agency_name=row["agency_name"],
        role=row["role"],
        team_type=row["team_type"],
        phone=row["phone"],
        channel=row["channel"],
        location=row["location"],
        availability=row["availability"],
        is_demo=bool(row["is_demo"]),
    )


def list_emergency_contacts(
    team_type: str | None = None,
    search: str | None = None,
) -> list[EmergencyContactResponse]:
    """Return emergency coordination contacts ordered by ID, with optional filters."""
    clauses: list[str] = []
    params: list[object] = []

    if team_type is not None and team_type.strip():
        clauses.append("team_type = ?")
        params.append(team_type.strip())

    if search is not None and search.strip():
        pattern = f"%{search.strip()}%"
        clauses.append("(agency_name LIKE ? OR role LIKE ? OR location LIKE ?)")
        params.extend([pattern, pattern, pattern])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"SELECT * FROM emergency_contacts {where_sql} ORDER BY id ASC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [_row_to_contact_response(row) for row in rows]


def get_emergency_contact_by_id(contact_id: int) -> EmergencyContactResponse:
    """Fetch a single emergency contact by ID."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM emergency_contacts WHERE id = ?", (contact_id,)
        ).fetchone()
    if row is None:
        raise ContactNotFoundError(f"Contact {contact_id} not found")
    return _row_to_contact_response(row)


def create_emergency_contact(
    payload: EmergencyContactCreate,
) -> EmergencyContactResponse:
    """Store a new rescue team or emergency contact."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO emergency_contacts (
                agency_name, role, team_type, phone, channel, location, availability, is_demo
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.agency_name,
                payload.role,
                payload.team_type,
                payload.phone,
                payload.channel,
                payload.location,
                payload.availability,
                1 if payload.is_demo else 0,
            ),
        )
        conn.commit()
        contact_id = int(cursor.lastrowid)
    return get_emergency_contact_by_id(contact_id)


def update_emergency_contact(
    contact_id: int,
    payload: EmergencyContactUpdate,
) -> EmergencyContactResponse:
    """Update an existing rescue team or emergency contact."""
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT * FROM emergency_contacts WHERE id = ?", (contact_id,)
        ).fetchone()
        if existing is None:
            raise ContactNotFoundError(f"Contact {contact_id} not found")

        conn.execute(
            """
            UPDATE emergency_contacts
            SET agency_name = ?,
                role = ?,
                team_type = ?,
                phone = ?,
                channel = ?,
                location = ?,
                availability = ?
            WHERE id = ?
            """,
            (
                payload.agency_name if payload.agency_name is not None else existing["agency_name"],
                payload.role if payload.role is not None else existing["role"],
                payload.team_type if payload.team_type is not None else existing["team_type"],
                payload.phone if payload.phone is not None else existing["phone"],
                payload.channel if payload.channel is not None else existing["channel"],
                payload.location if payload.location is not None else existing["location"],
                payload.availability if payload.availability is not None else existing["availability"],
                contact_id,
            ),
        )
        conn.commit()
    return get_emergency_contact_by_id(contact_id)


def delete_emergency_contact(contact_id: int) -> None:
    """Delete an emergency contact."""
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM emergency_contacts WHERE id = ?", (contact_id,)
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise ContactNotFoundError(f"Contact {contact_id} not found")
