from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app
from app.services.hazard_service import list_routing_active_hazards


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    test_db = tmp_path / "test_hazards.db"
    monkeypatch.setattr(settings, "database_path", str(test_db))
    return TestClient(create_app())

def _login(client: TestClient, email: str, password: str) -> str:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_seeded_demo_hazards_and_routing_eligibility_filters(
    tmp_path: Path, monkeypatch
) -> None:
    """Only verified hazards report affects_routing=True across filters."""
    with _make_client(tmp_path, monkeypatch) as client:
        all_resp = client.get("/api/hazards")
        assert all_resp.status_code == 200
        hazards = all_resp.json()
        assert len(hazards) == 8
        assert all(h["is_demo"] is True for h in hazards)

        verified = client.get("/api/hazards", params={"status": "verified"}).json()
        pending = client.get("/api/hazards", params={"status": "pending"}).json()
        rejected = client.get("/api/hazards", params={"status": "rejected"}).json()
        cleared = client.get("/api/hazards", params={"status": "cleared"}).json()

        assert len(verified) == 4
        assert len(pending) == 2
        assert len(rejected) == 1
        assert len(cleared) == 1

        assert all(h["affects_routing"] is True for h in verified)
        assert all(h["affects_routing"] is False for h in pending + rejected + cleared)

        routing_active = client.get("/api/hazards", params={"affects_routing": True}).json()
        assert len(routing_active) == 4
        assert len(list_routing_active_hazards()) == 4


def test_new_hazard_always_starts_pending_and_normalizes_inputs(
    tmp_path: Path, monkeypatch
) -> None:
    """New reports always start as pending even if caller attempts to pass status."""
    with _make_client(tmp_path, monkeypatch) as client:
        create_resp = client.post(
            "/api/hazards",
            json={
                "title": "",
                "hazard_type": "downed power line",
                "latitude": 28.635,
                "longitude": 77.225,
                "severity": "CRITICAL",
                "description": "Live sparks reported across sidewalk near bus bay.",
                "reporter_name": "   ",
                "status": "verified",
            },
        )
        assert create_resp.status_code == 201
        created = create_resp.json()
        assert created["status"] == "pending"
        assert created["affects_routing"] is False
        assert created["hazard_type"] == "power_line"
        assert created["severity"] == "critical"
        assert created["reporter_name"] == "Anonymous"
        assert created["title"] == "Downed Power Line Report"
        assert created["verified_by"] is None
        assert created["verified_at"] is None


def test_verify_and_clear_workflow_transitions(
    tmp_path: Path, monkeypatch
) -> None:
    """Pending -> verified enables routing impact; verified -> cleared disables it."""
    with _make_client(tmp_path, monkeypatch) as client:
        token = _login(client, "coordinator@byteforge.demo", "Coord@123")
        headers = {"Authorization": f"Bearer {token}"}

        created_resp = client.post(
            "/api/hazards",
            json={
                "title": "Canal Road Flood Surge (Demo)",
                "hazard_type": "flooded road",
                "latitude": 28.621,
                "longitude": 77.218,
                "severity": "high",
                "description": "Water rising over curb across two lanes.",
                "reporter_name": "Citizen-42",
            },
        )
        assert created_resp.status_code == 201

        created = created_resp.json()
        hazard_id = created["id"]
        assert created["status"] == "pending"
        assert created["affects_routing"] is False

        # Anonymous users cannot verify or clear hazards.
        assert client.post(
            f"/api/hazards/{hazard_id}/verify"
        ).status_code == 401

        assert client.post(
            f"/api/hazards/{hazard_id}/clear"
        ).status_code == 401

        # Cannot clear a pending hazard directly.
        bad_clear = client.post(
            f"/api/hazards/{hazard_id}/clear",
            headers=headers,
        )
        assert bad_clear.status_code == 409

        # Verify pending -> verified.
        verify_resp = client.post(
            f"/api/hazards/{hazard_id}/verify",
            headers=headers,
            json={
                "reviewer": "Coordinator Alpha",
                "notes": "Confirmed via traffic camera.",
            },
        )
        assert verify_resp.status_code == 200

        verified = verify_resp.json()
        assert verified["status"] == "verified"
        assert verified["affects_routing"] is True
        assert verified["verified_by"] == "Coordinator Alpha"
        assert verified["verification_notes"] == "Confirmed via traffic camera."
        assert verified["verified_at"] is not None

        # Cannot verify or reject once verified.
        assert client.post(
            f"/api/hazards/{hazard_id}/verify",
            headers=headers,
        ).status_code == 409

        assert client.post(
            f"/api/hazards/{hazard_id}/reject",
            headers=headers,
        ).status_code == 409

        # Clear verified -> cleared.
        clear_resp = client.post(
            f"/api/hazards/{hazard_id}/clear",
            headers=headers,
            json={
                "reviewer": "Coordinator Alpha",
                "notes": "Drains cleared road.",
            },
        )
        assert clear_resp.status_code == 200

        cleared = clear_resp.json()
        assert cleared["status"] == "cleared"
        assert cleared["affects_routing"] is False
        assert cleared["verification_notes"] == "Drains cleared road."

        # Cannot clear again once cleared.
        assert client.post(
            f"/api/hazards/{hazard_id}/clear",
            headers=headers,
        ).status_code == 409

def test_reject_workflow_never_affects_routing(
    tmp_path: Path, monkeypatch
) -> None:
    """Pending -> rejected excludes report permanently from routing."""
    with _make_client(tmp_path, monkeypatch) as client:
        token = _login(client, "coordinator@byteforge.demo", "Coord@123")
        headers = {"Authorization": f"Bearer {token}"}

        created_resp = client.post(
            "/api/hazards",
            json={
                "hazard_type": "blocked_bridge",
                "latitude": 28.619,
                "longitude": 77.232,
                "severity": "medium",
                "description": "Unconfirmed debris sighting on bridge approach.",
            },
        )
        assert created_resp.status_code == 201
        hazard_id = created_resp.json()["id"]

        reject_resp = client.post(
            f"/api/hazards/{hazard_id}/reject",
            headers=headers,
            json={
                "reviewer": "Dispatch Lead",
                "notes": "Patrol confirmed bridge is open.",
            },
        )
        assert reject_resp.status_code == 200

        rejected = reject_resp.json()
        assert rejected["status"] == "rejected"
        assert rejected["affects_routing"] is False
        assert rejected["verified_by"] == "Dispatch Lead"

        # Rejected reports cannot be verified or cleared.
        assert client.post(
            f"/api/hazards/{hazard_id}/verify",
            headers=headers,
        ).status_code == 409

        assert client.post(
            f"/api/hazards/{hazard_id}/clear",
            headers=headers,
        ).status_code == 409

        routing_ids = {h.id for h in list_routing_active_hazards()}
        assert hazard_id not in routing_ids

def test_hazard_validation_and_404_errors(tmp_path: Path, monkeypatch) -> None:
    """Invalid coordinates, types, severities, descriptions, and missing IDs return errors."""
    with _make_client(tmp_path, monkeypatch) as client:
        # Invalid hazard_type
        assert (
            client.post(
                "/api/hazards",
                json={
                    "hazard_type": "sinkhole",
                    "latitude": 28.6,
                    "longitude": 77.2,
                    "severity": "high",
                    "description": "Invalid type check.",
                },
            ).status_code
            == 422
        )

        # Invalid severity
        assert (
            client.post(
                "/api/hazards",
                json={
                    "hazard_type": "flooded_road",
                    "latitude": 28.6,
                    "longitude": 77.2,
                    "severity": "extreme",
                    "description": "Invalid severity check.",
                },
            ).status_code
            == 422
        )

        # Out-of-range coordinates
        assert (
            client.post(
                "/api/hazards",
                json={
                    "hazard_type": "flooded_road",
                    "latitude": 95.0,
                    "longitude": 77.2,
                    "severity": "low",
                    "description": "Out of range latitude.",
                },
            ).status_code
            == 422
        )

        # Too short / whitespace description
        assert (
            client.post(
                "/api/hazards",
                json={
                    "hazard_type": "flooded_road",
                    "latitude": 28.6,
                    "longitude": 77.2,
                    "severity": "low",
                    "description": "  ",
                },
            ).status_code
            == 422
        )
        
        token = _login(client, "coordinator@byteforge.demo", "Coord@123")
        headers = {"Authorization": f"Bearer {token}"}

        # Nonexistent IDs
               # Nonexistent IDs.
        assert client.get("/api/hazards/99999").status_code == 404

        assert client.post(
            "/api/hazards/99999/verify",
            headers=headers,
        ).status_code == 404

        assert client.post(
            "/api/hazards/99999/reject",
            headers=headers,
        ).status_code == 404

        assert client.post(
            "/api/hazards/99999/clear",
            headers=headers,
        ).status_code == 404