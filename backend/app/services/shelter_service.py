"""Database service operations and business rules for shelter management."""

from __future__ import annotations

import json
import sqlite3

from app.db.database import get_connection, utc_now_iso
from app.schemas.shelter import (
    OperationalStatus,
    ShelterCapacityDetail,
    ShelterCapacitySummaryResponse,
    ShelterCapacityUpdate,
    ShelterCreate,
    ShelterResourcesResponse,
    ShelterResponse,
    ShelterUpdate,
)


class ShelterNotFoundError(LookupError):
    """Raised when a requested shelter ID does not exist."""


class ShelterValidationError(ValueError):
    """Raised when merged shelter state violates capacity or supply invariants."""


def compute_available_beds(
    total_beds: int,
    occupied_beds: int,
    operational_status: OperationalStatus,
) -> int:
    """Calculate beds available for new evacuees based on capacity and status."""
    if operational_status in ("closed", "full"):
        return 0
    return max(0, total_beds - occupied_beds)


def resolve_operational_status(
    requested_status: OperationalStatus | None,
    total_beds: int,
    occupied_beds: int,
    previous_status: OperationalStatus | None = None,
) -> OperationalStatus:
    """Resolve consistent operational status from explicit status and bed occupancy."""
    effective_request = requested_status if requested_status is not None else previous_status
    if effective_request == "closed":
        return "closed"
    if total_beds == 0 or occupied_beds >= total_beds:
        return "full"
    if requested_status == "full":
        return "full"
    return "open"


def _row_to_shelter_response(row: sqlite3.Row) -> ShelterResponse:
    facilities = json.loads(row["facilities_json"])
    status: OperationalStatus = row["operational_status"]
    available = compute_available_beds(
        total_beds=row["total_beds"],
        occupied_beds=row["occupied_beds"],
        operational_status=status,
    )
    return ShelterResponse(
        id=row["id"],
        name=row["name"],
        sector=row["sector"],
        latitude=row["latitude"],
        longitude=row["longitude"],
        total_beds=row["total_beds"],
        occupied_beds=row["occupied_beds"],
        available_beds=available,
        facilities=facilities,
        operational_status=status,
        is_demo=bool(row["is_demo"]),
        last_updated=row["last_updated"],
        resources=ShelterResourcesResponse(
            food_units=row["food_units"],
            water_liters=row["water_liters"],
            medical_kits=row["medical_kits"],
            last_updated=row["resources_last_updated"],
        ),
    )


_BASE_SELECT = """
SELECT
    s.id,
    s.name,
    s.sector,
    s.latitude,
    s.longitude,
    s.total_beds,
    s.occupied_beds,
    s.facilities_json,
    s.operational_status,
    s.is_demo,
    s.last_updated,
    COALESCE(r.food_units, 0) AS food_units,
    COALESCE(r.water_liters, 0) AS water_liters,
    COALESCE(r.medical_kits, 0) AS medical_kits,
    COALESCE(r.last_updated, s.last_updated) AS resources_last_updated
FROM shelters s
LEFT JOIN shelter_resources r ON r.shelter_id = s.id
"""


def list_shelters(
    status_filter: OperationalStatus | None = None,
    search: str | None = None,
) -> list[ShelterResponse]:
    """Return all shelters optionally filtered by operational status and search text."""
    clauses: list[str] = []
    params: list[object] = []

    if status_filter is not None:
        clauses.append("s.operational_status = ?")
        params.append(status_filter)

    if search is not None and search.strip():
        pattern = f"%{search.strip()}%"
        clauses.append("(s.name LIKE ? OR s.sector LIKE ?)")
        params.extend([pattern, pattern])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"{_BASE_SELECT} {where_sql} ORDER BY s.id ASC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_shelter_response(row) for row in rows]


def get_shelter_by_id(shelter_id: int) -> ShelterResponse:
    """Fetch a single shelter and its resources by ID."""
    with get_connection() as conn:
        row = conn.execute(f"{_BASE_SELECT} WHERE s.id = ?", (shelter_id,)).fetchone()
    if row is None:
        raise ShelterNotFoundError(f"Shelter {shelter_id} not found")
    return _row_to_shelter_response(row)


def create_shelter(payload: ShelterCreate) -> ShelterResponse:
    """Create a new shelter and its resource inventory record."""
    resolved_status = resolve_operational_status(
        requested_status=payload.operational_status,
        total_beds=payload.total_beds,
        occupied_beds=payload.occupied_beds,
    )
    now = utc_now_iso()

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO shelters (
                name, sector, latitude, longitude,
                total_beds, occupied_beds, facilities_json,
                operational_status, is_demo, last_updated
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name,
                payload.sector,
                payload.latitude,
                payload.longitude,
                payload.total_beds,
                payload.occupied_beds,
                json.dumps(payload.facilities),
                resolved_status,
                1 if payload.is_demo else 0,
                now,
            ),
        )
        shelter_id = cursor.lastrowid
        conn.execute(
            """
            INSERT INTO shelter_resources (
                shelter_id, food_units, water_liters, medical_kits, last_updated
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                shelter_id,
                payload.resources.food_units,
                payload.resources.water_liters,
                payload.resources.medical_kits,
                now,
            ),
        )
        conn.commit()

    return get_shelter_by_id(int(shelter_id))


def update_shelter(shelter_id: int, payload: ShelterUpdate) -> ShelterResponse:
    """Update shelter metadata, bed counts, status, and resource quantities."""
    with get_connection() as conn:
        existing = conn.execute(
            f"{_BASE_SELECT} WHERE s.id = ?",
            (shelter_id,),
        ).fetchone()
        if existing is None:
            raise ShelterNotFoundError(f"Shelter {shelter_id} not found")

        new_total = (
            payload.total_beds if payload.total_beds is not None else existing["total_beds"]
        )
        new_occupied = (
            payload.occupied_beds
            if payload.occupied_beds is not None
            else existing["occupied_beds"]
        )

        if new_occupied > new_total:
            raise ShelterValidationError(
                f"occupied_beds ({new_occupied}) cannot exceed total_beds ({new_total})"
            )

        resolved_status = resolve_operational_status(
            requested_status=payload.operational_status,
            total_beds=new_total,
            occupied_beds=new_occupied,
            previous_status=existing["operational_status"],
        )

        new_name = payload.name if payload.name is not None else existing["name"]
        new_sector = payload.sector if payload.sector is not None else existing["sector"]
        new_lat = payload.latitude if payload.latitude is not None else existing["latitude"]
        new_lng = payload.longitude if payload.longitude is not None else existing["longitude"]
        new_facilities = (
            json.dumps(payload.facilities)
            if payload.facilities is not None
            else existing["facilities_json"]
        )
        new_is_demo = (
            (1 if payload.is_demo else 0)
            if payload.is_demo is not None
            else existing["is_demo"]
        )

        res_update = payload.resources
        new_food = (
            res_update.food_units
            if res_update is not None and res_update.food_units is not None
            else existing["food_units"]
        )
        new_water = (
            res_update.water_liters
            if res_update is not None and res_update.water_liters is not None
            else existing["water_liters"]
        )
        new_medical = (
            res_update.medical_kits
            if res_update is not None and res_update.medical_kits is not None
            else existing["medical_kits"]
        )

        now = utc_now_iso()
        conn.execute(
            """
            UPDATE shelters
            SET name = ?,
                sector = ?,
                latitude = ?,
                longitude = ?,
                total_beds = ?,
                occupied_beds = ?,
                facilities_json = ?,
                operational_status = ?,
                is_demo = ?,
                last_updated = ?
            WHERE id = ?
            """,
            (
                new_name,
                new_sector,
                new_lat,
                new_lng,
                new_total,
                new_occupied,
                new_facilities,
                resolved_status,
                new_is_demo,
                now,
                shelter_id,
            ),
        )
        conn.execute(
            """
            INSERT INTO shelter_resources (
                shelter_id, food_units, water_liters, medical_kits, last_updated
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(shelter_id) DO UPDATE SET
                food_units = excluded.food_units,
                water_liters = excluded.water_liters,
                medical_kits = excluded.medical_kits,
                last_updated = excluded.last_updated
            """,
            (shelter_id, new_food, new_water, new_medical, now),
        )
        conn.commit()

    return get_shelter_by_id(shelter_id)


def delete_shelter(shelter_id: int) -> None:
    """Delete a shelter and its associated resource inventory."""
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM shelters WHERE id = ?", (shelter_id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise ShelterNotFoundError(f"Shelter {shelter_id} not found")


def _to_capacity_detail(shelter: ShelterResponse) -> ShelterCapacityDetail:
    rate = (
        round((shelter.occupied_beds / shelter.total_beds) * 100.0, 2)
        if shelter.total_beds > 0
        else 0.0
    )
    return ShelterCapacityDetail(
        shelter_id=shelter.id,
        name=shelter.name,
        sector=shelter.sector,
        total_beds=shelter.total_beds,
        occupied_beds=shelter.occupied_beds,
        available_beds=shelter.available_beds,
        occupancy_rate=rate,
        operational_status=shelter.operational_status,
        last_updated=shelter.last_updated,
    )


def get_shelter_capacity_summary() -> ShelterCapacitySummaryResponse:
    """Aggregate bed capacity and availability across all shelters."""
    shelters = list_shelters()
    total_beds = sum(s.total_beds for s in shelters)
    occupied_beds = sum(s.occupied_beds for s in shelters)
    available_beds = sum(s.available_beds for s in shelters)
    occupancy_rate = round((occupied_beds / total_beds) * 100.0, 2) if total_beds > 0 else 0.0

    return ShelterCapacitySummaryResponse(
        total_shelters=len(shelters),
        open_shelters=sum(1 for s in shelters if s.operational_status == "open"),
        full_shelters=sum(1 for s in shelters if s.operational_status == "full"),
        closed_shelters=sum(1 for s in shelters if s.operational_status == "closed"),
        total_beds=total_beds,
        occupied_beds=occupied_beds,
        available_beds=available_beds,
        occupancy_rate=occupancy_rate,
        shelters=[_to_capacity_detail(s) for s in shelters],
    )


def get_shelter_capacity(shelter_id: int) -> ShelterCapacityDetail:
    """Return bed capacity and occupancy metrics for a single shelter."""
    return _to_capacity_detail(get_shelter_by_id(shelter_id))


def update_shelter_capacity(
    shelter_id: int,
    payload: ShelterCapacityUpdate,
) -> ShelterCapacityDetail:
    """Update bed capacity or occupancy (via absolute count or bed_delta) for a shelter."""
    existing = get_shelter_by_id(shelter_id)
    new_total = payload.total_beds if payload.total_beds is not None else existing.total_beds

    if payload.bed_delta is not None:
        new_occupied = existing.occupied_beds + payload.bed_delta
    elif payload.occupied_beds is not None:
        new_occupied = payload.occupied_beds
    else:
        new_occupied = existing.occupied_beds

    if new_occupied < 0:
        raise ShelterValidationError(
            f"occupied_beds ({new_occupied}) cannot be negative"
        )
    if new_occupied > new_total:
        raise ShelterValidationError(
            f"occupied_beds ({new_occupied}) cannot exceed total_beds ({new_total})"
        )

    updated = update_shelter(
        shelter_id,
        ShelterUpdate(
            total_beds=new_total,
            occupied_beds=new_occupied,
            operational_status=payload.operational_status,
        ),
    )
    return _to_capacity_detail(updated)
