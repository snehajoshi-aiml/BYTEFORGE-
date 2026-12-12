from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.database import get_connection
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    test_db = tmp_path / "test_shelters.db"
    monkeypatch.setattr(settings, "database_path", str(test_db))
    return TestClient(create_app())


def _admin_headers(client: TestClient) -> dict[str, str]:
    """Authenticate as the demo shelter administrator."""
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


def test_seeded_demo_shelters_and_filter_queries(
    tmp_path: Path, monkeypatch
) -> None:
    """Startup seeds synthetic demo shelters and supports status/search filtering."""
    with _make_client(tmp_path, monkeypatch) as client:
        all_resp = client.get("/api/shelters")
        assert all_resp.status_code == 200
        shelters = all_resp.json()
        assert len(shelters) == 6
        assert all(s["is_demo"] is True for s in shelters)

        open_resp = client.get("/api/shelters", params={"status": "open"})
        full_resp = client.get("/api/shelters", params={"status": "full"})
        closed_resp = client.get("/api/shelters", params={"status": "closed"})
        assert len(open_resp.json()) == 4
        assert len(full_resp.json()) == 1
        assert len(closed_resp.json()) == 1

        search_resp = client.get(
            "/api/shelters", params={"search": "Polytechnic"}
        )
        assert search_resp.status_code == 200
        matched = search_resp.json()
        assert len(matched) == 1
        assert "Polytechnic" in matched[0]["name"]


def test_create_get_update_delete_shelter_lifecycle(
    tmp_path: Path, monkeypatch
) -> None:
    """Full CRUD lifecycle persists shelter and resource quantities in SQLite."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _admin_headers(client)

        create_resp = client.post(
            "/api/shelters",
            headers=headers,
            json={
                "name": "Riverbend Relief Gym (Demo)",
                "sector": "Sector G - Test Valley",
                "latitude": 28.63,
                "longitude": 77.22,
                "total_beds": 100,
                "occupied_beds": 35,
                "facilities": [
                    "Medical First Aid",
                    "Backup Generator",
                    "medical first aid",
                ],
                "operational_status": "open",
                "is_demo": True,
                "resources": {
                    "food_units": 300,
                    "water_liters": 900,
                    "medical_kits": 25,
                },
            },
        )
        assert create_resp.status_code == 201
        created = create_resp.json()
        shelter_id = created["id"]
        assert created["available_beds"] == 65
        assert created["operational_status"] == "open"
        assert created["facilities"] == ["Medical First Aid", "Backup Generator"]
        assert created["resources"]["food_units"] == 300
        assert created["resources"]["water_liters"] == 900
        assert created["resources"]["medical_kits"] == 25

        get_resp = client.get(f"/api/shelters/{shelter_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["name"] == "Riverbend Relief Gym (Demo)"

        # Fill remaining beds -> auto transitions to full with 0 available beds.
        fill_resp = client.put(
            f"/api/shelters/{shelter_id}",
            headers=headers,
            json={
                "occupied_beds": 100,
                "resources": {"food_units": 260},
            },
        )
        assert fill_resp.status_code == 200
        filled = fill_resp.json()
        assert filled["operational_status"] == "full"
        assert filled["available_beds"] == 0
        assert filled["resources"]["food_units"] == 260
        assert filled["resources"]["water_liters"] == 900

        # Free beds without forcing status -> transitions back to open.
        reopen_resp = client.put(
            f"/api/shelters/{shelter_id}",
            headers=headers,
            json={"occupied_beds": 70},
        )
        assert reopen_resp.status_code == 200
        reopened = reopen_resp.json()
        assert reopened["operational_status"] == "open"
        assert reopened["available_beds"] == 30

        # Explicitly close shelter -> stays closed and reports 0 available beds.
        close_resp = client.put(
            f"/api/shelters/{shelter_id}",
            headers=headers,
            json={"operational_status": "closed"},
        )
        assert close_resp.status_code == 200
        closed = close_resp.json()
        assert closed["operational_status"] == "closed"
        assert closed["available_beds"] == 0

        # Delete shelter -> cascades to shelter_resources.
        del_resp = client.delete(
            f"/api/shelters/{shelter_id}",
            headers=headers,
        )
        assert del_resp.status_code == 200
        assert del_resp.json() == {"status": "deleted", "id": shelter_id}

        assert client.get(f"/api/shelters/{shelter_id}").status_code == 404
        with get_connection() as conn:
            res_row = conn.execute(
                "SELECT * FROM shelter_resources WHERE shelter_id = ?",
                (shelter_id,),
            ).fetchone()
            assert res_row is None


def test_create_shelter_at_full_occupancy_sets_full_status(
    tmp_path: Path, monkeypatch
) -> None:
    """Creating a shelter with occupied_beds == total_beds resolves status to full."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _admin_headers(client)
        resp = client.post(
            "/api/shelters",
            headers=headers,
            json={
                "name": "Full Capacity Annex (Demo)",
                "latitude": 28.62,
                "longitude": 77.21,
                "total_beds": 50,
                "occupied_beds": 50,
                "operational_status": "open",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["operational_status"] == "full"
        assert data["available_beds"] == 0


def test_validation_rejects_invalid_occupancy_and_negative_values(
    tmp_path: Path, monkeypatch
) -> None:
    """Invalid bed occupancy, negative quantities, and missing shelters return errors."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _admin_headers(client)

        # occupied_beds > total_beds on POST.
        bad_post = client.post(
            "/api/shelters",
            headers=headers,
            json={
                "name": "Invalid Occupancy Shelter",
                "latitude": 28.6,
                "longitude": 77.2,
                "total_beds": 40,
                "occupied_beds": 45,
            },
        )
        assert bad_post.status_code == 422

        # Negative resource quantity on POST.
        bad_resource = client.post(
            "/api/shelters",
            headers=headers,
            json={
                "name": "Negative Supply Shelter",
                "latitude": 28.6,
                "longitude": 77.2,
                "total_beds": 40,
                "occupied_beds": 10,
                "resources": {"water_liters": -5},
            },
        )
        assert bad_resource.status_code == 422

        # Blank whitespace name.
        bad_name = client.post(
            "/api/shelters",
            headers=headers,
            json={
                "name": "   ",
                "latitude": 28.6,
                "longitude": 77.2,
                "total_beds": 10,
                "occupied_beds": 0,
            },
        )
        assert bad_name.status_code == 422

        # Partial PUT exceeding existing total_beds (seeded id=1 has total_beds=180).
        bad_put_occ = client.put(
            "/api/shelters/1",
            headers=headers,
            json={"occupied_beds": 200},
        )
        assert bad_put_occ.status_code == 422

        # Partial PUT lowering total_beds below existing occupied_beds.
        bad_put_total = client.put(
            "/api/shelters/1",
            headers=headers,
            json={"total_beds": 20},
        )
        assert bad_put_total.status_code == 422

        # Nonexistent IDs.
        assert client.get("/api/shelters/99999").status_code == 404
        assert (
            client.put(
                "/api/shelters/99999",
                headers=headers,
                json={"occupied_beds": 1},
            ).status_code
            == 404
        )
        assert (
            client.delete(
                "/api/shelters/99999",
                headers=headers,
            ).status_code
            == 404
        )


def test_deleted_shelters_are_not_reseeded_on_restart(
    tmp_path: Path, monkeypatch
) -> None:
    """Deleting all shelters prevents automatic demo re-seeding on subsequent startup."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _admin_headers(client)
        for shelter in client.get("/api/shelters").json():
            response = client.delete(
                f"/api/shelters/{shelter['id']}",
                headers=headers,
            )
            assert response.status_code == 200

        assert client.get("/api/shelters").json() == []

    with _make_client(tmp_path, monkeypatch) as client_restarted:
        assert client_restarted.get("/api/shelters").json() == []