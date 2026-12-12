from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shelters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    sector TEXT NOT NULL DEFAULT '',
    latitude REAL NOT NULL CHECK (latitude >= -90.0 AND latitude <= 90.0),
    longitude REAL NOT NULL CHECK (longitude >= -180.0 AND longitude <= 180.0),
    total_beds INTEGER NOT NULL CHECK (total_beds >= 0),
    occupied_beds INTEGER NOT NULL CHECK (occupied_beds >= 0 AND occupied_beds <= total_beds),
    facilities_json TEXT NOT NULL DEFAULT '[]',
    operational_status TEXT NOT NULL CHECK (operational_status IN ('open', 'full', 'closed')),
    is_demo INTEGER NOT NULL DEFAULT 1 CHECK (is_demo IN (0, 1)),
    last_updated TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shelter_resources (
    shelter_id INTEGER PRIMARY KEY,
    food_units INTEGER NOT NULL DEFAULT 0 CHECK (food_units >= 0),
    water_liters INTEGER NOT NULL DEFAULT 0 CHECK (water_liters >= 0),
    medical_kits INTEGER NOT NULL DEFAULT 0 CHECK (medical_kits >= 0),
    last_updated TEXT NOT NULL,
    FOREIGN KEY (shelter_id) REFERENCES shelters(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS hazards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    hazard_type TEXT NOT NULL CHECK (
        hazard_type IN (
            'flooded_road',
            'waterlogged_street',
            'blocked_bridge',
            'power_line',
            'damaged_road',
            'other_obstruction'
        )
    ),
    latitude REAL NOT NULL CHECK (latitude >= -90.0 AND latitude <= 90.0),
    longitude REAL NOT NULL CHECK (longitude >= -180.0 AND longitude <= 180.0),
    severity TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    description TEXT NOT NULL,
    reporter_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'verified', 'rejected', 'cleared')),
    road_segment_id TEXT,
    client_request_id TEXT,
    verified_by TEXT,
    verification_notes TEXT NOT NULL DEFAULT '',
    verified_at TEXT,
    is_demo INTEGER NOT NULL DEFAULT 1 CHECK (is_demo IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS emergency_contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agency_name TEXT NOT NULL,
    role TEXT NOT NULL,
    team_type TEXT NOT NULL DEFAULT 'coordination',
    phone TEXT NOT NULL,
    channel TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    availability TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 1 CHECK (is_demo IN (0, 1))
);

CREATE TABLE IF NOT EXISTS emergency_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('info', 'advisory', 'warning', 'critical')),
    category TEXT NOT NULL CHECK (category IN ('flood', 'evacuation', 'shelter', 'infrastructure', 'weather', 'general')),
    affected_area TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK (status IN ('active', 'acknowledged', 'resolved')),
    issued_by TEXT NOT NULL DEFAULT 'Demo Operations Center',
    is_demo INTEGER NOT NULL DEFAULT 1 CHECK (is_demo IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS road_nodes (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    latitude REAL NOT NULL CHECK (latitude >= -90.0 AND latitude <= 90.0),
    longitude REAL NOT NULL CHECK (longitude >= -180.0 AND longitude <= 180.0),
    is_demo INTEGER NOT NULL DEFAULT 1 CHECK (is_demo IN (0, 1))
);

CREATE TABLE IF NOT EXISTS road_segments (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_node TEXT NOT NULL,
    target_node TEXT NOT NULL,
    distance_km REAL NOT NULL CHECK (distance_km >= 0),
    road_condition TEXT NOT NULL,
    base_blocked INTEGER NOT NULL DEFAULT 0 CHECK (base_blocked IN (0, 1)),
    is_demo INTEGER NOT NULL DEFAULT 1 CHECK (is_demo IN (0, 1)),
    FOREIGN KEY (source_node) REFERENCES road_nodes(id),
    FOREIGN KEY (target_node) REFERENCES road_nodes(id)
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('citizen', 'emergency_coordinator', 'shelter_admin', 'rescue_volunteer')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    is_demo INTEGER NOT NULL DEFAULT 0 CHECK (is_demo IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_sessions (
    jti TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0 CHECK (revoked IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS login_attempts (
    attempt_key TEXT PRIMARY KEY,
    failed_count INTEGER NOT NULL DEFAULT 0,
    window_start TEXT NOT NULL,
    locked_until TEXT
);

CREATE TABLE IF NOT EXISTS sos_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    latitude REAL NOT NULL CHECK (latitude >= -90.0 AND latitude <= 90.0),
    longitude REAL NOT NULL CHECK (longitude >= -180.0 AND longitude <= 180.0),
    people_count INTEGER NOT NULL CHECK (people_count >= 1),
    urgency TEXT NOT NULL CHECK (urgency IN ('low', 'medium', 'high', 'critical')),
    medical_needs TEXT NOT NULL DEFAULT '',
    contact_info TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL CHECK (status IN ('open', 'assigned', 'in_progress', 'rescued', 'cancelled')),
    reporter_user_id INTEGER,
    assigned_volunteer_id INTEGER,
    is_demo INTEGER NOT NULL DEFAULT 1 CHECK (is_demo IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS volunteers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    skills TEXT NOT NULL DEFAULT '',
    latitude REAL NOT NULL CHECK (latitude >= -90.0 AND latitude <= 90.0),
    longitude REAL NOT NULL CHECK (longitude >= -180.0 AND longitude <= 180.0),
    availability TEXT NOT NULL CHECK (availability IN ('available', 'assigned', 'off_duty')),
    current_sos_id INTEGER,
    task_status TEXT NOT NULL DEFAULT 'idle' CHECK (task_status IN ('idle', 'dispatched', 'en_route', 'on_site', 'completed')),
    is_demo INTEGER NOT NULL DEFAULT 1 CHECK (is_demo IN (0, 1)),
    updated_at TEXT NOT NULL
);

CREATE VIEW IF NOT EXISTS roads AS
SELECT
    id,
    source_node AS start_node,
    target_node AS end_node,
    distance_km AS distance,
    CASE WHEN base_blocked = 1 THEN 'blocked' ELSE 'open' END AS status
FROM road_segments;

CREATE VIEW IF NOT EXISTS flood_zones AS
SELECT
    id,
    latitude,
    longitude,
    severity,
    status
FROM hazards
WHERE hazard_type = 'flooded_road';

CREATE VIEW IF NOT EXISTS alerts AS
SELECT
    id,
    title,
    message AS description,
    severity,
    affected_area AS location,
    created_at AS timestamp
FROM emergency_alerts;
"""

DEMO_SEED_SHELTERS = [
    {
        "name": "Vidyanagar Community Relief Center (Demo)",
        "sector": "Sector A — Vidyanagar, Hubballi",
        "latitude": 15.3712,
        "longitude": 75.1185,
        "total_beds": 180,
        "occupied_beds": 38,
        "facilities": ["Medical First Aid", "Backup Generator", "Potable Water"],
        "operational_status": "open",
        "food_units": 620,
        "water_liters": 1400,
        "medical_kits": 45,
    },
    {
        "name": "Unkal Civic Auditorium Shelter (Demo)",
        "sector": "Sector B — Central Hubballi",
        "latitude": 15.3647,
        "longitude": 75.1240,
        "total_beds": 150,
        "occupied_beds": 86,
        "facilities": ["Family Quarters", "Food Distribution", "Charging Station"],
        "operational_status": "open",
        "food_units": 480,
        "water_liters": 1150,
        "medical_kits": 32,
    },
    {
        "name": "Keshwapur Polytechnic Evacuation Hub (Demo)",
        "sector": "Sector C — Keshwapur, Hubballi",
        "latitude": 15.3675,
        "longitude": 75.1460,
        "total_beds": 120,
        "occupied_beds": 102,
        "facilities": ["Medical First Aid", "Pet-Friendly Wing"],
        "operational_status": "open",
        "food_units": 290,
        "water_liters": 760,
        "medical_kits": 28,
    },
    {
        "name": "Old Hubballi High School Shelter (Demo)",
        "sector": "Sector D — Old Hubballi",
        "latitude": 15.3442,
        "longitude": 75.1190,
        "total_beds": 140,
        "occupied_beds": 45,
        "facilities": ["Wheelchair Access", "Backup Generator", "Food Distribution"],
        "operational_status": "open",
        "food_units": 510,
        "water_liters": 1280,
        "medical_kits": 36,
    },
    {
        "name": "Gokul Road Sports Complex Refuge (Demo)",
        "sector": "Sector E — Gokul Road, Hubballi",
        "latitude": 15.3595,
        "longitude": 75.0965,
        "total_beds": 90,
        "occupied_beds": 90,
        "facilities": ["Emergency Triage", "Potable Water"],
        "operational_status": "full",
        "food_units": 340,
        "water_liters": 820,
        "medical_kits": 40,
    },
    {
        "name": "Deshpande Nagar Municipal Hall Shelter (Demo)",
        "sector": "Sector F — Deshpande Nagar, Hubballi",
        "latitude": 15.3515,
        "longitude": 75.1385,
        "total_beds": 110,
        "occupied_beds": 0,
        "facilities": ["Communication Relay", "Backup Generator"],
        "operational_status": "closed",
        "food_units": 200,
        "water_liters": 600,
        "medical_kits": 20,
    },
]


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted as ISO-8601."""
    return datetime.now(timezone.utc).isoformat()


def _seed_demo_shelters(conn: sqlite3.Connection) -> None:
    """Seed clearly labelled synthetic demonstration shelters once per database."""
    already_seeded = conn.execute(
        "SELECT value FROM app_metadata WHERE key = 'seeded_demo_shelters'"
    ).fetchone()
    if already_seeded is not None:
        return

    existing_count = conn.execute("SELECT COUNT(*) FROM shelters").fetchone()[0]
    if existing_count == 0:
        now = utc_now_iso()
        for item in DEMO_SEED_SHELTERS:
            cursor = conn.execute(
                """
                INSERT INTO shelters (
                    name, sector, latitude, longitude,
                    total_beds, occupied_beds, facilities_json,
                    operational_status, is_demo, last_updated
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    item["name"],
                    item["sector"],
                    item["latitude"],
                    item["longitude"],
                    item["total_beds"],
                    item["occupied_beds"],
                    json.dumps(item["facilities"]),
                    item["operational_status"],
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO shelter_resources (
                    shelter_id, food_units, water_liters, medical_kits, last_updated
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    cursor.lastrowid,
                    item["food_units"],
                    item["water_liters"],
                    item["medical_kits"],
                    now,
                ),
            )

    conn.execute(
        """
        INSERT OR REPLACE INTO app_metadata (key, value)
        VALUES ('seeded_demo_shelters', '1')
        """
    )


DEMO_SEED_HAZARDS = [
    {
        "title": "Unkal Nala Underpass Flooding (Demo)",
        "hazard_type": "flooded_road",
        "latitude": 15.3690,
        "longitude": 75.1345,
        "severity": "critical",
        "description": "Simulated 1.1m standing floodwater across both lanes; impassable for evacuee vehicles.",
        "reporter_name": "Demo Field Unit A",
        "status": "verified",
        "road_segment_id": "SEG-03",
        "verified_by": "Demo Coordinator",
        "verification_notes": "Confirmed via synthetic patrol log; road closed for routing.",
    },
    {
        "title": "Keshwapur Canal Bridge Closure (Demo)",
        "hazard_type": "blocked_bridge",
        "latitude": 15.3608,
        "longitude": 75.1435,
        "severity": "high",
        "description": "Simulated bridge closure due to flood debris accumulation against support piers.",
        "reporter_name": "Demo Bridge Patrol",
        "status": "verified",
        "road_segment_id": "SEG-06",
        "verified_by": "Demo Coordinator",
        "verification_notes": "Barricades deployed in synthetic scenario.",
    },
    {
        "title": "Channamma Circle Feeder Line Downed Poles (Demo)",
        "hazard_type": "power_line",
        "latitude": 15.3578,
        "longitude": 75.1188,
        "severity": "medium",
        "description": "Simulated downed overhead distribution lines blocking eastbound approach.",
        "reporter_name": "Demo Utility Dispatch",
        "status": "verified",
        "road_segment_id": "SEG-09",
        "verified_by": "Demo Coordinator",
        "verification_notes": "Utility isolation requested; route excluded.",
    },
    {
        "title": "Gokul Road Culvert Waterlogging (Demo)",
        "hazard_type": "waterlogged_street",
        "latitude": 15.3520,
        "longitude": 75.1060,
        "severity": "low",
        "description": "Simulated shallow waterlogging on roadway shoulder.",
        "reporter_name": "Demo Sector Watch",
        "status": "verified",
        "road_segment_id": "SEG-12",
        "verified_by": "Demo Coordinator",
        "verification_notes": "Verified low-severity waterlogging.",
    },
    {
        "title": "Old Hubballi Market Road Inundation (Demo)",
        "hazard_type": "flooded_road",
        "latitude": 15.3490,
        "longitude": 75.1265,
        "severity": "medium",
        "description": "Unverified citizen report of rising curb-deep stormwater along service road.",
        "reporter_name": "anon-demo-402",
        "status": "pending",
        "road_segment_id": "SEG-18",
        "verified_by": None,
        "verification_notes": "",
    },
    {
        "title": "Vidyanagar Substation Transformer Arcing (Demo)",
        "hazard_type": "power_line",
        "latitude": 15.3675,
        "longitude": 75.1255,
        "severity": "high",
        "description": "Unverified report of downed feeder cable near junction; awaiting coordinator verification.",
        "reporter_name": "Citizen Reporter (Demo)",
        "status": "pending",
        "road_segment_id": "SEG-11",
        "verified_by": None,
        "verification_notes": "",
    },
    {
        "title": "Deshpande Nagar Footbridge Advisory (Demo)",
        "hazard_type": "blocked_bridge",
        "latitude": 15.3532,
        "longitude": 75.1342,
        "severity": "low",
        "description": "Debris cleared after inspection; crossing reopened in synthetic timeline.",
        "reporter_name": "Demo Field Unit B",
        "status": "cleared",
        "road_segment_id": "SEG-19",
        "verified_by": "Demo Coordinator",
        "verification_notes": "Cleared after structural check.",
    },
    {
        "title": "Unkal Cross Duplicate Obstruction Report (Demo)",
        "hazard_type": "damaged_road",
        "latitude": 15.3655,
        "longitude": 75.1298,
        "severity": "medium",
        "description": "Synthetic unconfirmed report found clear upon check; marked rejected.",
        "reporter_name": "anon-demo-118",
        "status": "rejected",
        "road_segment_id": "SEG-10",
        "verified_by": "Demo Coordinator",
        "verification_notes": "No road damage present at reported coordinates.",
    },
]

DEMO_ROAD_NODES = [
    {"id": "N_NW", "name": "Vidyanagar Hub (Demo)", "latitude": 15.3712, "longitude": 75.1185},
    {"id": "N_NC", "name": "Unkal North Junction (Demo)", "latitude": 15.3702, "longitude": 75.1290},
    {"id": "N_NE", "name": "Keshwapur North Overlook (Demo)", "latitude": 15.3725, "longitude": 75.1425},
    {"id": "N_MID_W", "name": "Hosur Cross Junction (Demo)", "latitude": 15.3652, "longitude": 75.1080},
    {"id": "N_MID", "name": "Unkal Civic Hub (Demo)", "latitude": 15.3647, "longitude": 75.1240},
    {"id": "N_MID_E", "name": "Keshwapur West Junction (Demo)", "latitude": 15.3665, "longitude": 75.1375},
    {"id": "N_EAST", "name": "Keshwapur Polytechnic Hub (Demo)", "latitude": 15.3675, "longitude": 75.1460},
    {"id": "N_WEST", "name": "Gokul Road Hub (Demo)", "latitude": 15.3595, "longitude": 75.0965},
    {"id": "N_SW_MID", "name": "Channamma Circle Junction (Demo)", "latitude": 15.3545, "longitude": 75.1145},
    {"id": "N_SC", "name": "Station Road Junction (Demo)", "latitude": 15.3535, "longitude": 75.1285},
    {"id": "N_SE_MID", "name": "Keshwapur Canal Approach (Demo)", "latitude": 15.3560, "longitude": 75.1415},
    {"id": "N_SOUTH", "name": "Old Hubballi Hub (Demo)", "latitude": 15.3442, "longitude": 75.1190},
    {"id": "N_HILL", "name": "Deshpande Nagar Hub (Demo)", "latitude": 15.3515, "longitude": 75.1385},
]

DEMO_ROAD_SEGMENTS = [
    ("SEG-01", "North Ridge Link (Demo)", "N_NW", "N_NC", 1.05, "clear"),
    ("SEG-02", "Western Ridge Road (Demo)", "N_NW", "N_MID_W", 1.12, "clear"),
    ("SEG-03", "Riverfront Arterial Underpass (Demo)", "N_NC", "N_MID_E", 1.05, "underpass"),
    ("SEG-04", "Upper Bypass Boulevard (Demo)", "N_NC", "N_NE", 1.08, "elevated"),
    ("SEG-05", "East Terrace Connector (Demo)", "N_NE", "N_EAST", 1.06, "clear"),
    ("SEG-06", "East Canal Crossing Bridge (Demo)", "N_SE_MID", "N_EAST", 1.05, "bridge_deck"),
    ("SEG-07", "Polytechnic Highland Road (Demo)", "N_MID_E", "N_EAST", 1.08, "elevated"),
    ("SEG-08", "Civic West Avenue (Demo)", "N_MID_W", "N_MID", 1.05, "arterial"),
    ("SEG-09", "Midtown Feeder Avenue (Demo)", "N_SW_MID", "N_MID", 1.05, "arterial"),
    ("SEG-10", "Midtown Crossway (Demo)", "N_MID", "N_MID_E", 1.04, "arterial"),
    ("SEG-11", "Central North Parkway (Demo)", "N_MID", "N_NC", 1.06, "arterial"),
    ("SEG-12", "Westgate Culvert Road (Demo)", "N_WEST", "N_SOUTH", 1.10, "low_lying"),
    ("SEG-13", "West Crossing Arterial (Demo)", "N_WEST", "N_MID_W", 1.08, "clear"),
    ("SEG-14", "West Basin Connector (Demo)", "N_MID_W", "N_SW_MID", 1.06, "clear"),
    ("SEG-15", "South Basin Highway (Demo)", "N_SW_MID", "N_SOUTH", 1.04, "arterial"),
    ("SEG-16", "Cross-Basin Street (Demo)", "N_SW_MID", "N_SC", 1.05, "clear"),
    ("SEG-17", "Central South Corridor (Demo)", "N_MID", "N_SC", 1.07, "elevated"),
    ("SEG-18", "Southern Ring Road (Demo)", "N_SC", "N_SOUTH", 1.08, "low_lying"),
    ("SEG-19", "Hillcrest Approach (Demo)", "N_SC", "N_HILL", 1.06, "bridge_deck"),
    ("SEG-20", "Canal Approach Road (Demo)", "N_MID_E", "N_SE_MID", 1.06, "clear"),
    ("SEG-21", "East Bank Road (Demo)", "N_SE_MID", "N_HILL", 1.07, "clear"),
    ("SEG-22", "East-Central Link (Demo)", "N_MID_E", "N_SC", 1.06, "clear"),
]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Calculate great-circle distance in kilometers between two lat/lng coordinates."""
    earth_radius_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lng / 2) ** 2
    )
    return 2.0 * earth_radius_km * math.asin(min(1.0, math.sqrt(a)))


def _seed_demo_hazards(conn: sqlite3.Connection) -> None:
    """Seed clearly labelled synthetic demonstration hazards once per database."""
    already_seeded = conn.execute(
        "SELECT value FROM app_metadata WHERE key = 'seeded_demo_hazards'"
    ).fetchone()
    if already_seeded is not None:
        return

    existing_count = conn.execute("SELECT COUNT(*) FROM hazards").fetchone()[0]
    if existing_count == 0:
        now = utc_now_iso()
        for item in DEMO_SEED_HAZARDS:
            verified_at = now if item["status"] in ("verified", "rejected", "cleared") else None
            conn.execute(
                """
                INSERT INTO hazards (
                    title, hazard_type, latitude, longitude, severity,
                    description, reporter_name, status, road_segment_id, verified_by,
                    verification_notes, verified_at, is_demo, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    item["title"],
                    item["hazard_type"],
                    item["latitude"],
                    item["longitude"],
                    item["severity"],
                    item["description"],
                    item["reporter_name"],
                    item["status"],
                    item.get("road_segment_id"),
                    item["verified_by"],
                    item["verification_notes"],
                    verified_at,
                    now,
                    now,
                ),
            )

    conn.execute(
        """
        INSERT OR REPLACE INTO app_metadata (key, value)
        VALUES ('seeded_demo_hazards', '1')
        """
    )


def _ensure_hazards_columns(conn: sqlite3.Connection) -> None:
    """Ensure Phase 4/5 columns and idempotency index exist on pre-existing hazards tables."""
    columns = {row[1] for row in conn.execute("PRAGMA table_info(hazards)").fetchall()}
    if "road_segment_id" not in columns:
        conn.execute("ALTER TABLE hazards ADD COLUMN road_segment_id TEXT")
    if "client_request_id" not in columns:
        conn.execute("ALTER TABLE hazards ADD COLUMN client_request_id TEXT")
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_hazards_client_request_id
        ON hazards(client_request_id)
        WHERE client_request_id IS NOT NULL
        """
    )


DEMO_SEED_CONTACTS = [
    {
        "agency_name": "Regional Flood Coordination Desk (Demo)",
        "role": "Flood & Evacuation Routing",
        "team_type": "coordination",
        "phone": "+1-555-0101",
        "channel": "Demo VHF Ch. 16",
        "location": "Sector B — Midtown Ops",
        "availability": "24/7 (Synthetic Demo)",
    },
    {
        "agency_name": "Municipal Shelter Operations Hub (Demo)",
        "role": "Bed Allocation & Intake",
        "team_type": "shelter",
        "phone": "+1-555-0102",
        "channel": "Demo Dispatch Ext. 204",
        "location": "Sector A — North Highland",
        "availability": "24/7 (Synthetic Demo)",
    },
    {
        "agency_name": "Grid & Power Line Isolation Unit (Demo)",
        "role": "Downed Line Clearance",
        "team_type": "utility",
        "phone": "+1-555-0103",
        "channel": "Demo Utility Hotline",
        "location": "Sector E — West Crossing",
        "availability": "24/7 (Synthetic Demo)",
    },
    {
        "agency_name": "Mobile Medical Triage Support (Demo)",
        "role": "Emergency Medical Kits",
        "team_type": "medical",
        "phone": "+1-555-0104",
        "channel": "Demo Med Relay",
        "location": "Sector D — South Plain",
        "availability": "24/7 (Synthetic Demo)",
    },
]

DEMO_SEED_ALERTS = [
    {
        "title": "Riverfront Arterial Flash Flood Closure (Demo)",
        "message": "Simulated floodwaters exceed 1.0m on Riverfront Arterial Underpass. Use Upper Bypass Boulevard detour.",
        "severity": "critical",
        "category": "flood",
        "affected_area": "North Central — East Midtown Corridor",
        "status": "active",
        "issued_by": "Demo Flood Command",
    },
    {
        "title": "Westgate Sports Complex At Capacity (Demo)",
        "message": "Westgate Sports Complex Refuge has reached 100% synthetic capacity (90/90 beds). Redirect evacuees to North Ridge or South Basin.",
        "severity": "warning",
        "category": "shelter",
        "affected_area": "Sector E — West Crossing",
        "status": "active",
        "issued_by": "Demo Shelter Coordination",
    },
    {
        "title": "Old Mill Creek Footbridge Cleared (Demo)",
        "message": "Synthetic inspection completed; crossing advisory resolved.",
        "severity": "info",
        "category": "infrastructure",
        "affected_area": "South Central — Hillcrest",
        "status": "resolved",
        "issued_by": "Demo Engineering Unit",
    },
]


def _ensure_contacts_columns(conn: sqlite3.Connection) -> None:
    """Add team_type and location columns to pre-existing emergency_contacts tables."""
    columns = {
        row[1] for row in conn.execute("PRAGMA table_info(emergency_contacts)").fetchall()
    }
    if "team_type" not in columns:
        conn.execute(
            "ALTER TABLE emergency_contacts ADD COLUMN team_type TEXT NOT NULL DEFAULT 'coordination'"
        )
    if "location" not in columns:
        conn.execute(
            "ALTER TABLE emergency_contacts ADD COLUMN location TEXT NOT NULL DEFAULT ''"
        )


def _seed_demo_contacts(conn: sqlite3.Connection) -> None:
    """Seed clearly labelled synthetic emergency contacts once per database."""
    already_seeded = conn.execute(
        "SELECT value FROM app_metadata WHERE key = 'seeded_demo_contacts'"
    ).fetchone()
    if already_seeded is not None:
        return

    if conn.execute("SELECT COUNT(*) FROM emergency_contacts").fetchone()[0] == 0:
        for item in DEMO_SEED_CONTACTS:
            conn.execute(
                """
                INSERT INTO emergency_contacts (
                    agency_name, role, team_type, phone, channel, location, availability, is_demo
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    item["agency_name"],
                    item["role"],
                    item["team_type"],
                    item["phone"],
                    item["channel"],
                    item["location"],
                    item["availability"],
                ),
            )

    conn.execute(
        """
        INSERT OR REPLACE INTO app_metadata (key, value)
        VALUES ('seeded_demo_contacts', '1')
        """
    )


def _seed_demo_alerts(conn: sqlite3.Connection) -> None:
    """Seed clearly labelled synthetic emergency alerts once per database."""
    already_seeded = conn.execute(
        "SELECT value FROM app_metadata WHERE key = 'seeded_demo_alerts'"
    ).fetchone()
    if already_seeded is not None:
        return

    if conn.execute("SELECT COUNT(*) FROM emergency_alerts").fetchone()[0] == 0:
        now = utc_now_iso()
        for item in DEMO_SEED_ALERTS:
            resolved_at = now if item["status"] == "resolved" else None
            conn.execute(
                """
                INSERT INTO emergency_alerts (
                    title, message, severity, category, affected_area,
                    status, issued_by, is_demo, created_at, updated_at, resolved_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                """,
                (
                    item["title"],
                    item["message"],
                    item["severity"],
                    item["category"],
                    item["affected_area"],
                    item["status"],
                    item["issued_by"],
                    now,
                    now,
                    resolved_at,
                ),
            )

    conn.execute(
        """
        INSERT OR REPLACE INTO app_metadata (key, value)
        VALUES ('seeded_demo_alerts', '1')
        """
    )


def _seed_demo_users(conn: sqlite3.Connection) -> None:
    """Seed clearly labelled demonstration accounts for all 4 RBAC roles."""
    already_seeded = conn.execute(
        "SELECT value FROM app_metadata WHERE key = 'seeded_demo_users'"
    ).fetchone()
    if already_seeded is not None:
        return

    from app.core.security import hash_password

    demo_accounts = [
        ("citizen@byteforge.demo", "Asha Patil (Demo Citizen)", "Citizen@123", "citizen"),
        (
            "coordinator@byteforge.demo",
            "Ravi Kulkarni (Demo Coordinator)",
            "Coord@123",
            "emergency_coordinator",
        ),
        (
            "shelter@byteforge.demo",
            "Meera Joshi (Demo Shelter Admin)",
            "Shelter@123",
            "shelter_admin",
        ),
        (
            "volunteer@byteforge.demo",
            "Vikram Desai (Demo Volunteer)",
            "Volunteer@123",
            "rescue_volunteer",
        ),
    ]
    now = utc_now_iso()
    for email, full_name, password, role in demo_accounts:
        existing = conn.execute(
            "SELECT 1 FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing is None:
            conn.execute(
                """
                INSERT INTO users (
                    email, full_name, password_hash, role, is_active, is_demo, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, 1, 1, ?, ?)
                """,
                (email, full_name, hash_password(password), role, now, now),
            )

    conn.execute(
        """
        INSERT OR REPLACE INTO app_metadata (key, value)
        VALUES ('seeded_demo_users', '1')
        """
    )


def _seed_demo_sos_and_volunteers(conn: sqlite3.Connection) -> None:
    """Seed clearly labelled simulated volunteers and SOS requests."""
    already_seeded = conn.execute(
        "SELECT value FROM app_metadata WHERE key = 'seeded_demo_sos_volunteers'"
    ).fetchone()
    if already_seeded is not None:
        return

    now = utc_now_iso()
    if conn.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0] == 0:
        demo_volunteers = [
            ("Vikram Desai (Demo)", "Boat Rescue, First Aid", 15.3660, 75.1200, "available"),
            ("Sneha Rao (Demo)", "Medical Triage, Swift Water", 15.3580, 75.1120, "available"),
            ("Kiran Naik (Demo)", "Heavy Debris Clearance", 15.3690, 75.1380, "available"),
        ]
        for name, skills, lat, lng, avail in demo_volunteers:
            conn.execute(
                """
                INSERT INTO volunteers (
                    name, skills, latitude, longitude, availability,
                    current_sos_id, task_status, is_demo, updated_at
                )
                VALUES (?, ?, ?, ?, ?, NULL, 'idle', 1, ?)
                """,
                (name, skills, lat, lng, avail, now),
            )

    if conn.execute("SELECT COUNT(*) FROM sos_requests").fetchone()[0] == 0:
        demo_sos = [
            (
                15.3692,
                75.1340,
                4,
                "high",
                "Elderly mobility assistance",
                "+1-555-0181 (Demo)",
                "Family stranded near Unkal Nala underpass (Simulated Demo).",
                "open",
            ),
            (
                15.3548,
                75.1150,
                2,
                "medium",
                "Insulin supply needed",
                "+1-555-0182 (Demo)",
                "Two residents requesting transport near Channamma Circle (Simulated Demo).",
                "open",
            ),
        ]
        for lat, lng, people, urgency, med, contact, desc, st in demo_sos:
            conn.execute(
                """
                INSERT INTO sos_requests (
                    latitude, longitude, people_count, urgency, medical_needs,
                    contact_info, description, status, is_demo, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (lat, lng, people, urgency, med, contact, desc, st, now, now),
            )

    conn.execute(
        """
        INSERT OR REPLACE INTO app_metadata (key, value)
        VALUES ('seeded_demo_sos_volunteers', '1')
        """
    )


def _seed_demo_road_network(conn: sqlite3.Connection) -> None:
    """Seed synthetic road nodes, weighted segments, and documented hazard links once."""
    has_legacy_delhi = conn.execute(
        "SELECT 1 FROM road_nodes WHERE latitude > 20.0 LIMIT 1"
    ).fetchone()
    if has_legacy_delhi is not None:
        conn.execute("DELETE FROM road_segments")
        conn.execute("DELETE FROM road_nodes")
        conn.execute("DELETE FROM app_metadata WHERE key = 'seeded_demo_road_network'")

    already_seeded = conn.execute(
        "SELECT value FROM app_metadata WHERE key = 'seeded_demo_road_network'"
    ).fetchone()
    if already_seeded is not None:
        return

    node_lookup = {node["id"]: node for node in DEMO_ROAD_NODES}
    if conn.execute("SELECT COUNT(*) FROM road_nodes").fetchone()[0] == 0:
        for node in DEMO_ROAD_NODES:
            conn.execute(
                """
                INSERT INTO road_nodes (id, name, latitude, longitude, is_demo)
                VALUES (?, ?, ?, ?, 1)
                """,
                (node["id"], node["name"], node["latitude"], node["longitude"]),
            )

    if conn.execute("SELECT COUNT(*) FROM road_segments").fetchone()[0] == 0:
        for seg_id, name, src_id, dst_id, factor, condition in DEMO_ROAD_SEGMENTS:
            src = node_lookup[src_id]
            dst = node_lookup[dst_id]
            straight_km = haversine_km(
                src["latitude"], src["longitude"], dst["latitude"], dst["longitude"]
            )
            distance_km = round(straight_km * factor, 4)
            conn.execute(
                """
                INSERT INTO road_segments (
                    id, name, source_node, target_node,
                    distance_km, road_condition, base_blocked, is_demo
                )
                VALUES (?, ?, ?, ?, ?, ?, 0, 1)
                """,
                (seg_id, name, src_id, dst_id, distance_km, condition),
            )

    # Backfill explicit documented segment links on seeded demo hazards when upgrading DB.
    for item in DEMO_SEED_HAZARDS:
        seg_id = item.get("road_segment_id")
        if seg_id:
            conn.execute(
                """
                UPDATE hazards
                SET road_segment_id = ?
                WHERE title = ? AND is_demo = 1 AND road_segment_id IS NULL
                """,
                (seg_id, item["title"]),
            )

    conn.execute(
        """
        INSERT OR REPLACE INTO app_metadata (key, value)
        VALUES ('seeded_demo_road_network', '1')
        """
    )


def init_database(db_path: Path | None = None) -> Path:
    """Initialize SQLite schema and seed synthetic demo shelters, hazards, and road network."""
    target = db_path or settings.resolved_database_path
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.executescript(SCHEMA_SQL)
        _ensure_hazards_columns(conn)
        _ensure_contacts_columns(conn)
        _seed_demo_shelters(conn)
        _seed_demo_hazards(conn)
        _seed_demo_road_network(conn)
        _seed_demo_contacts(conn)
        _seed_demo_alerts(conn)
        _seed_demo_users(conn)
        _seed_demo_sos_and_volunteers(conn)
        conn.commit()
    return target


@contextmanager
def get_connection(db_path: Path | None = None) -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection configured with row factory and foreign keys."""
    target = db_path or settings.resolved_database_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
    finally:
        conn.close()


def check_database_health(db_path: Path | None = None) -> bool:
    """Execute a lightweight query to verify SQLite connectivity."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT 1").fetchone()
        return row is not None and row[0] == 1
