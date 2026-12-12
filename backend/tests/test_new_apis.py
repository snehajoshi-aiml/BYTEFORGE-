from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    test_db = tmp_path / "test_all_apis.db"
    monkeypatch.setattr(settings, "database_path", str(test_db))
    return TestClient(create_app())

def _admin_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={
            "email": "shelter@byteforge.demo",
            "password": "Shelter@123",
        },
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def test_shelter_capacity_endpoints(tmp_path: Path, monkeypatch) -> None:
    """Shelter Capacity API tracks totals, occupancy rates, and bed_delta updates."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _admin_headers(client)
        summary = client.get("/api/shelters/capacity", headers=headers)
        assert summary.status_code == 200
        s_data = summary.json()
        assert s_data["total_shelters"] == 6
        assert s_data["total_beds"] == 790
        assert s_data["available_beds"] == 319

        detail = client.get("/api/shelters/1/capacity", headers=headers)
        assert detail.status_code == 200
        assert detail.json()["available_beds"] == 142
        
        # Anonymous capacity updates must be rejected.
        anonymous_update = client.patch(
            "/api/shelters/1/capacity",
            json={"bed_delta": 1},
        )
        assert anonymous_update.status_code == 401

        # Check in 10 evacuees via bed_delta
        checked_in = client.patch("/api/shelters/1/capacity", json={"bed_delta": 10}, headers=headers)
        assert checked_in.status_code == 200
        assert checked_in.json()["occupied_beds"] == 48
        assert checked_in.json()["available_beds"] == 132

        # Exceeding total_beds is rejected
        too_many = client.patch("/api/shelters/1/capacity", json={"bed_delta": 500}, headers=headers)
        assert too_many.status_code == 422

        assert client.get("/api/shelters/99999/capacity", headers=headers).status_code == 404


def test_road_network_crud_and_accessibility_endpoints(
    tmp_path: Path, monkeypatch
) -> None:
    """Road Network API stores nodes/segments and enforces hazard-block conflicts."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _admin_headers(client)
        roads = client.get("/api/roads", headers=headers)
        assert roads.status_code == 200
        assert len(roads.json()) == 22

        accessible_only = client.get("/api/roads", params={"accessible": True}, headers=headers).json()
        blocked_only = client.get("/api/roads", params={"accessible": False}, headers=headers).json()
        assert len(accessible_only) == 18
        assert len(blocked_only) == 4

        # Cannot mark SEG-03 accessible while verified Hazard #1 blocks it
        conflict = client.patch("/api/roads/SEG-03/accessibility", json={"accessible": True}, headers=headers)
        assert conflict.status_code == 409

        # Create a new node and road segment
        node_resp = client.post(
            "/api/roads/nodes",
            json={
                "id": "N_TEMP",
                "name": "Temporary Relief Junction (Demo)",
                "latitude": 28.6500,
                "longitude": 77.2200,
            },
        )
        assert node_resp.status_code == 201

        seg_resp = client.post(
            "/api/roads",
            json={
                "id": "SEG-99",
                "name": "Temp Relief Connector (Demo)",
                "source_node": "N_NW",
                "target_node": "N_TEMP",
                "road_condition": "clear",
                "accessible": True,
            },
        )
        assert seg_resp.status_code == 201
        assert seg_resp.json()["accessible"] is True
        assert seg_resp.json()["distance_km"] > 0

        # Toggle accessibility off then delete
        closed = client.patch("/api/roads/SEG-99/accessibility", json={"accessible": False}, headers=headers)
        assert closed.status_code == 200
        assert closed.json()["accessible"] is False
        assert closed.json()["blocked"] is True

        assert client.delete("/api/roads/SEG-99", headers=headers).status_code == 200
        assert client.get("/api/roads/SEG-99", headers=headers).status_code == 404


def test_dijkstra_astar_and_compare_route_endpoints(
    tmp_path: Path, monkeypatch
) -> None:
    """Dedicated /dijkstra, /astar, and /compare endpoints agree on optimal routes."""
    with _make_client(tmp_path, monkeypatch) as client:
        payload = {
            "start_latitude": 15.3652,
            "start_longitude": 75.1080,
            "required_beds": 10,
            "travel_mode": "vehicle",
        }

        headers = _admin_headers(client)
        d_resp = client.post("/api/routes/dijkstra", json=payload, headers=headers)
        a_resp = client.post("/api/routes/astar", json=payload, headers=headers)
        c_resp = client.post("/api/routes/compare", json=payload, headers=headers)

        assert d_resp.status_code == 200
        assert a_resp.status_code == 200
        assert c_resp.status_code == 200

        assert d_resp.json()["algorithm"] == "dijkstra"
        assert a_resp.json()["algorithm"] == "astar"
        c_data = c_resp.json()
        assert c_data["costs_match"] is True
        assert c_data["astar_visited_nodes"] <= c_data["dijkstra_visited_nodes"]


def test_emergency_alerts_crud_lifecycle(tmp_path: Path, monkeypatch) -> None:
    """Emergency Alerts API supports creation, filtering, acknowledge, resolve, and delete."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _admin_headers(client)
        seeded = client.get("/api/alerts", headers=headers)
        assert seeded.status_code == 200
        assert len(seeded.json()) == 3

        created = client.post(
            "/api/alerts",
            json={
                "title": "Sector C Flash Flood Warning (Demo)",
                "message": "Avoid low-lying roads near East Terrace.",
                "severity": "critical",
                "category": "flood",
                "affected_area": "Sector C",
            },
        )
        assert created.status_code == 201
        alert_id = created.json()["id"]
        assert created.json()["status"] == "active"

        ack = client.post(f"/api/alerts/{alert_id}/acknowledge", headers=headers)
        assert ack.status_code == 200
        assert ack.json()["status"] == "acknowledged"

        res = client.post(f"/api/alerts/{alert_id}/resolve", headers=headers)
        assert res.status_code == 200
        assert res.json()["status"] == "resolved"
        assert res.json()["resolved_at"] is not None

        assert client.delete(f"/api/alerts/{alert_id}", headers=headers).status_code == 200
        assert client.get(f"/api/alerts/{alert_id}", headers=headers).status_code == 404


def test_emergency_contacts_crud_and_dashboard_stats(
    tmp_path: Path, monkeypatch
) -> None:
    """Contacts CRUD and Dashboard Statistics APIs return accurate live SQLite data."""
    with _make_client(tmp_path, monkeypatch) as client:
        created_contact = client.post(
            "/api/contacts",
            json={
                "agency_name": "Swift Water Rescue Team 4 (Demo)",
                "role": "Boat Evacuation",
                "team_type": "rescue_team",
                "phone": "+1-555-0199",
                "channel": "Demo VHF Ch. 9",
                "location": "Sector C Dock",
                "availability": "24/7",
            },
        )
        assert created_contact.status_code == 201
        contact_id = created_contact.json()["id"]

        rescue_list = client.get("/api/contacts", params={"team_type": "rescue_team"}).json()
        assert len(rescue_list) == 1
        assert rescue_list[0]["id"] == contact_id

        updated = client.put(
            f"/api/contacts/{contact_id}",
            json={"location": "Sector A Staging"},
        )
        assert updated.status_code == 200
        assert updated.json()["location"] == "Sector A Staging"

        stats_resp = client.get("/api/dashboard/stats")
        assert stats_resp.status_code == 200
        stats = stats_resp.json()
        assert stats["shelters"]["total"] == 6
        assert stats["shelters"]["available_beds"] == 319
        assert stats["hazards"]["verified"] == 4
        assert stats["roads"]["total_segments"] == 22
        assert stats["roads"]["blocked_segments"] == 4
        assert stats["alerts"]["active"] == 2
        assert stats["contacts"]["total"] == 5

        assert client.delete(f"/api/contacts/{contact_id}").status_code == 200
        assert client.get(f"/api/contacts/{contact_id}").status_code == 404
