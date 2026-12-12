from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    test_db = tmp_path / "test_offline_support.db"
    monkeypatch.setattr(settings, "database_path", str(test_db))
    return TestClient(create_app())


def test_contacts_endpoint_returns_seeded_demo_contacts(
    tmp_path: Path, monkeypatch
) -> None:
    """GET /api/contacts returns clearly labelled synthetic demo contacts."""
    with _make_client(tmp_path, monkeypatch) as client:
        resp = client.get("/api/contacts")
        assert resp.status_code == 200
        contacts = resp.json()
        assert len(contacts) == 4
        assert all(c["is_demo"] is True for c in contacts)
        assert all("(Demo)" in c["agency_name"] for c in contacts)


def test_hazard_submission_is_idempotent_on_client_request_id(
    tmp_path: Path, monkeypatch
) -> None:
    """Replaying POST /api/hazards with the same client_request_id avoids duplicates."""
    with _make_client(tmp_path, monkeypatch) as client:
        payload = {
            "title": "Offline Queued Road Report (Demo)",
            "hazard_type": "flooded_road",
            "latitude": 28.625,
            "longitude": 77.221,
            "severity": "high",
            "description": "Queued while offline and synced twice.",
            "reporter_name": "Citizen-Offline-1",
            "client_request_id": "req-uuid-1234-5678",
        }

        first = client.post("/api/hazards", json=payload)
        second = client.post("/api/hazards", json=payload)

        assert first.status_code == 201
        assert second.status_code == 201
        first_data = first.json()
        second_data = second.json()
        assert first_data["id"] == second_data["id"]
        assert first_data["status"] == "pending"
        assert first_data["client_request_id"] == "req-uuid-1234-5678"

        all_hazards = client.get("/api/hazards").json()
        matching = [
            h for h in all_hazards if h["client_request_id"] == "req-uuid-1234-5678"
        ]
        assert len(matching) == 1
