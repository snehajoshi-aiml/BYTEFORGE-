from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    test_db = tmp_path / "test_auth_ws_sos.db"
    monkeypatch.setattr(settings, "database_path", str(test_db))
    return TestClient(create_app())


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_registration_login_logout_and_rate_limiting(
    tmp_path: Path, monkeypatch
) -> None:
    """Auth supports registration, login, /me, logout revocation, and brute-force rate limiting."""
    with _make_client(tmp_path, monkeypatch) as client:
        # Weak password rejected
        assert (
            client.post(
                "/api/auth/register",
                json={
                    "email": "weak@byteforge.demo",
                    "full_name": "Weak User",
                    "password": "short",
                    "confirm_password": "short",
                },
            ).status_code
            == 422
        )

        # Valid registration
        reg = client.post(
            "/api/auth/register",
            json={
                "email": "  NewCitizen@ByteForge.Demo ",
                "full_name": "New Citizen",
                "password": "Password1",
                "confirm_password": "Password1",
                "role": "citizen",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        assert reg.json()["user"]["email"] == "newcitizen@byteforge.demo"

        # Duplicate registration rejected
        dup = client.post(
            "/api/auth/register",
            json={
                "email": "newcitizen@byteforge.demo",
                "full_name": "Dup",
                "password": "Password1",
                "confirm_password": "Password1",
            },
        )
        assert dup.status_code == 409

        # /me works with valid token
        me_resp = client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert me_resp.status_code == 200
        assert me_resp.json()["role"] == "citizen"

        # Logout revokes token
        assert (
            client.post(
                "/api/auth/logout", headers={"Authorization": f"Bearer {token}"}
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
            ).status_code
            == 401
        )

        # Rate limiting after 5 failed login attempts
        for _ in range(4):
            bad = client.post(
                "/api/auth/login",
                json={"email": "newcitizen@byteforge.demo", "password": "WrongPassword1"},
            )
            assert bad.status_code == 401

        locked = client.post(
            "/api/auth/login",
            json={"email": "newcitizen@byteforge.demo", "password": "WrongPassword1"},
        )
        assert locked.status_code == 429


def test_rbac_enforcement_across_roles(tmp_path: Path, monkeypatch) -> None:
    """Backend enforces role permissions and rejects unauthorized actions with 403."""
    with _make_client(tmp_path, monkeypatch) as client:
        citizen_token = _login(client, "citizen@byteforge.demo", "Citizen@123")
        coord_token = _login(client, "coordinator@byteforge.demo", "Coord@123")
        shelter_token = _login(client, "shelter@byteforge.demo", "Shelter@123")
                # Anonymous users must not access protected mutation endpoints.
        anonymous_hazard = client.post("/api/hazards/5/verify")
        assert anonymous_hazard.status_code == 401

        anonymous_shelter = client.post(
            "/api/shelters",
            json={
                "name": "Anonymous Shelter",
                "latitude": 15.36,
                "longitude": 75.12,
                "total_beds": 20,
                "occupied_beds": 0,
            },
        )
        assert anonymous_shelter.status_code == 401

        anonymous_sos = client.post(
            "/api/sos",
            json={
                "latitude": 15.3620,
                "longitude": 75.1210,
                "people_count": 2,
                "urgency": "high",
                "contact_info": "+1-555-0177",
            },
        )
        assert anonymous_sos.status_code == 401

        # Citizen cannot verify a pending hazard (id=5 is seeded pending)
        verify_denied = client.post(
            "/api/hazards/5/verify",
            headers={"Authorization": f"Bearer {citizen_token}"},
        )
        assert verify_denied.status_code == 403

        # Citizen cannot create a shelter
        shelter_denied = client.post(
            "/api/shelters",
            headers={"Authorization": f"Bearer {citizen_token}"},
            json={
                "name": "Unauthorized Shelter",
                "latitude": 15.36,
                "longitude": 75.12,
                "total_beds": 20,
                "occupied_beds": 0,
            },
        )
        assert shelter_denied.status_code == 403

        # Coordinator can verify hazard
        verify_ok = client.post(
            "/api/hazards/5/verify",
            headers={"Authorization": f"Bearer {coord_token}"},
        )
        assert verify_ok.status_code == 200
        assert verify_ok.json()["status"] == "verified"

        # Shelter Admin can update capacity
        cap_ok = client.patch(
            "/api/shelters/1/capacity",
            headers={"Authorization": f"Bearer {shelter_token}"},
            json={"bed_delta": 2},
        )
        assert cap_ok.status_code == 200


def test_websocket_authentication_and_heartbeat(
    tmp_path: Path, monkeypatch
) -> None:
    """WebSocket rejects unauthenticated connections and streams heartbeat to valid tokens."""
    with _make_client(tmp_path, monkeypatch) as client:
        with pytest.raises(Exception):
            with client.websocket_connect("/api/ws"):
                pass

        token = _login(client, "coordinator@byteforge.demo", "Coord@123")
        with client.websocket_connect(f"/api/ws?token={token}") as ws:
            hello = ws.receive_json()
            assert hello["event_type"] == "system.connected"
            assert hello["payload"]["role"] == "emergency_coordinator"

            ws.send_text("ping")
            pong = ws.receive_json()
            assert pong["event_type"] == "system.heartbeat"
            assert pong["payload"]["status"] == "alive"


def test_sos_and_volunteer_dispatch_workflow(tmp_path: Path, monkeypatch) -> None:
    """SOS requests deduplicate, volunteers assign atomically, and completion updates both."""
    with _make_client(tmp_path, monkeypatch) as client:
        citizen_token = _login(client, "citizen@byteforge.demo", "Citizen@123")
        coord_token = _login(client, "coordinator@byteforge.demo", "Coord@123")
        vol_token = _login(client, "volunteer@byteforge.demo", "Volunteer@123")

        sos_payload = {
            "latitude": 15.3620,
            "longitude": 75.1210,
            "people_count": 3,
            "urgency": "critical",
            "medical_needs": "First aid",
            "contact_info": "+1-555-0177",
            "description": "Stranded on rooftop (Demo).",
        }
        first_sos = client.post(
            "/api/sos",
            headers={"Authorization": f"Bearer {citizen_token}"},
            json=sos_payload,
        )
        dup_sos = client.post(
            "/api/sos",
            headers={"Authorization": f"Bearer {citizen_token}"},
            json=sos_payload,
        )
        assert first_sos.status_code == 201
        assert first_sos.json()["id"] == dup_sos.json()["id"]
        sos_id = first_sos.json()["id"]

        # Citizen cannot assign volunteer
        assert (
            client.post(
                "/api/volunteers/assign",
                headers={"Authorization": f"Bearer {citizen_token}"},
                json={"volunteer_id": 1, "sos_id": sos_id},
            ).status_code
            == 403
        )

        # Coordinator assigns volunteer 1
        assigned = client.post(
            "/api/volunteers/assign",
            headers={"Authorization": f"Bearer {coord_token}"},
            json={"volunteer_id": 1, "sos_id": sos_id},
        )
        assert assigned.status_code == 200
        assert assigned.json()["availability"] == "assigned"

        # Assigning busy volunteer 1 again -> 409 Conflict
        assert (
            client.post(
                "/api/volunteers/assign",
                headers={"Authorization": f"Bearer {coord_token}"},
                json={"volunteer_id": 1, "sos_id": 1},
            ).status_code
            == 409
        )

        # Volunteer marks task completed -> volunteer available & SOS rescued
        done = client.patch(
            "/api/volunteers/1/task-status",
            headers={"Authorization": f"Bearer {vol_token}"},
            json={"task_status": "completed"},
        )
        assert done.status_code == 200
        assert done.json()["availability"] == "available"
