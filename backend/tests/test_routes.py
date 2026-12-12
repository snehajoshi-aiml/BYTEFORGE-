from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    test_db = tmp_path / "test_routes.db"
    monkeypatch.setattr(settings, "database_path", str(test_db))
    return TestClient(create_app())


def test_dijkstra_and_astar_agree_and_select_nearest_open_shelter(
    tmp_path: Path, monkeypatch
) -> None:
    """Both Dijkstra and A* select the optimal open shelter and matching route cost."""
    with _make_client(tmp_path, monkeypatch) as client:
        for mode in ("vehicle", "walking"):
            astar_resp = client.post(
                "/api/routes/calculate",
                json={
                    "start_latitude": 15.3652,
                    "start_longitude": 75.1080,  # Near N_MID_W -> N_MID (Unkal Civic)
                    "required_beds": 10,
                    "travel_mode": mode,
                    "algorithm": "astar",
                },
            )
            dijkstra_resp = client.post(
                "/api/routes/calculate",
                json={
                    "start_latitude": 15.3652,
                    "start_longitude": 75.1080,
                    "required_beds": 10,
                    "travel_mode": mode,
                    "algorithm": "dijkstra",
                },
            )
            assert astar_resp.status_code == 200
            assert dijkstra_resp.status_code == 200

            a_data = astar_resp.json()
            d_data = dijkstra_resp.json()
            assert a_data["algorithm"] == "astar"
            assert d_data["algorithm"] == "dijkstra"
            assert a_data["selected_shelter"]["id"] == d_data["selected_shelter"]["id"]
            assert a_data["selected_shelter"]["name"].startswith("Vidyanagar")
            assert a_data["node_path"] == d_data["node_path"]
            assert a_data["distance_km"] == d_data["distance_km"]
            assert a_data["estimated_travel_cost"] == d_data["estimated_travel_cost"]
            assert len(a_data["route_coordinates"]) >= 2


def test_excludes_full_and_closed_shelters(tmp_path: Path, monkeypatch) -> None:
    """Starting at a full or closed shelter routes away to the best open shelter."""
    with _make_client(tmp_path, monkeypatch) as client:
        # Start directly at Gokul Road Sports Complex (id=5, status='full')
        from_full = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3595,
                "start_longitude": 75.0965,
                "travel_mode": "vehicle",
            },
        )
        assert from_full.status_code == 200
        selected_from_full = from_full.json()["selected_shelter"]
        assert selected_from_full["operational_status"] == "open"
        assert selected_from_full["id"] != 5

        # Start directly at Deshpande Nagar Municipal Hall (id=6, status='closed')
        from_closed = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3515,
                "start_longitude": 75.1385,
                "travel_mode": "vehicle",
            },
        )
        assert from_closed.status_code == 200
        selected_from_closed = from_closed.json()["selected_shelter"]
        assert selected_from_closed["operational_status"] == "open"
        assert selected_from_closed["id"] != 6


def test_required_bed_capacity_filters_shelters(tmp_path: Path, monkeypatch) -> None:
    """Shelters with insufficient available beds are excluded when required_beds is set."""
    with _make_client(tmp_path, monkeypatch) as client:
        # Start near Unkal Civic (64 available); require 120 beds -> must route to Vidyanagar (142)
        resp = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3647,
                "start_longitude": 75.1240,
                "required_beds": 120,
                "travel_mode": "vehicle",
            },
        )
        assert resp.status_code == 200
        shelter = resp.json()["selected_shelter"]
        assert shelter["available_beds"] >= 120
        assert shelter["name"].startswith("Vidyanagar")

        # Require more beds than any open shelter has -> meaningful 404
        impossible = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3647,
                "start_longitude": 75.1240,
                "required_beds": 500,
                "travel_mode": "vehicle",
            },
        )
        assert impossible.status_code == 404
        assert "500 available bed" in impossible.json()["detail"]


def test_verified_hazards_block_roads_while_pending_rejected_cleared_do_not(
    tmp_path: Path, monkeypatch
) -> None:
    """Only verified hazards block segments; pending, rejected, and cleared never do."""
    with _make_client(tmp_path, monkeypatch) as client:
        network = client.get("/api/routes/network").json()
        seg_map = {seg["id"]: seg for seg in network["segments"]}

        # Verified seeded hazards block SEG-03, SEG-06, SEG-09, SEG-12
        for seg_id in ("SEG-03", "SEG-06", "SEG-09", "SEG-12"):
            assert seg_map[seg_id]["blocked"] is True

        # Pending (SEG-11, SEG-18), cleared (SEG-19), and rejected (SEG-10) are NOT blocked
        for seg_id in ("SEG-11", "SEG-18", "SEG-19", "SEG-10"):
            assert seg_map[seg_id]["blocked"] is False

        # Submit a new PENDING hazard on SEG-02 (Western Ridge Road: N_MID_W <-> N_NW)
        pending_hazard = client.post(
            "/api/hazards",
            json={
                "title": "Unverified Western Ridge Water (Demo)",
                "hazard_type": "flooded_road",
                "latitude": 15.3680,
                "longitude": 75.1130,
                "severity": "critical",
                "description": "Unverified report on SEG-02.",
                "road_segment_id": "SEG-02",
            },
        ).json()
        assert pending_hazard["status"] == "pending"

        # Route from N_MID_W to Vidyanagar must STILL use SEG-02 while pending
        route_before = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3652,
                "start_longitude": 75.1080,
                "travel_mode": "vehicle",
            },
        ).json()
        assert "SEG-02" in route_before["used_segment_ids"]

        # Rejecting it keeps SEG-02 open
        assert client.post(f"/api/hazards/{pending_hazard['id']}/reject").status_code == 200
        route_after_reject = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3652,
                "start_longitude": 75.1080,
                "travel_mode": "vehicle",
            },
        ).json()
        assert "SEG-02" in route_after_reject["used_segment_ids"]


def test_proximity_alone_does_not_block_arbitrary_road(
    tmp_path: Path, monkeypatch
) -> None:
    """Verifying a hazard near a road coordinate without road_segment_id does not block roads."""
    with _make_client(tmp_path, monkeypatch) as client:
        before_blocked = {
            seg["id"]
            for seg in client.get("/api/routes/network").json()["segments"]
            if seg["blocked"]
        }

        # Coordinate right next to SEG-08, but road_segment_id is omitted (None)
        unmapped = client.post(
            "/api/hazards",
            json={
                "title": "Sidewalk Hazard Near Civic West (Demo)",
                "hazard_type": "power_line",
                "latitude": 28.6318,
                "longitude": 77.2110,
                "severity": "high",
                "description": "Hazard not mapped to road segment.",
            },
        ).json()
        assert client.post(f"/api/hazards/{unmapped['id']}/verify").status_code == 200

        after_blocked = {
            seg["id"]
            for seg in client.get("/api/routes/network").json()["segments"]
            if seg["blocked"]
        }
        assert after_blocked == before_blocked


def test_alternative_route_and_automatic_recalculation_on_verify_and_clear(
    tmp_path: Path, monkeypatch
) -> None:
    """Verifying or clearing a hazard affecting a tracked route automatically recalculates it."""
    with _make_client(tmp_path, monkeypatch) as client:
        # Start near N_NC (28.6435, 77.2245) requiring 130 beds (only North Ridge via SEG-01)
        # Or start at N_MID_W (28.6320, 77.2030) with required_beds=1 -> uses SEG-08 to Central Civic
        initial_resp = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3652,
                "start_longitude": 75.1080,
                "travel_mode": "vehicle",
                "algorithm": "astar",
            },
        )
        assert initial_resp.status_code == 200
        initial = initial_resp.json()
        route_id = initial["route_id"]
        assert "SEG-02" in initial["used_segment_ids"]
        assert initial["recalculated_from_hazard_change"] is False

        # Report and verify a hazard on SEG-02 -> triggers automatic recalculation
        h = client.post(
            "/api/hazards",
            json={
                "title": "Western Ridge Flood Blockage (Demo)",
                "hazard_type": "flooded_road",
                "latitude": 15.3680,
                "longitude": 75.1130,
                "severity": "critical",
                "description": "Verified blockage on Western Ridge Road.",
                "road_segment_id": "SEG-02",
            },
        ).json()
        assert client.post(f"/api/hazards/{h['id']}/verify").status_code == 200

        recalculated = client.get(f"/api/routes/{route_id}").json()
        assert recalculated["recalculated_from_hazard_change"] is True
        assert "SEG-02" not in recalculated["used_segment_ids"]
        assert recalculated["estimated_travel_cost"] >= initial["estimated_travel_cost"]

        # Clear the hazard -> route automatically recalculates back to using SEG-02
        assert client.post(f"/api/hazards/{h['id']}/clear").status_code == 200
        restored = client.get(f"/api/routes/{route_id}").json()
        assert restored["recalculated_from_hazard_change"] is True
        assert "SEG-02" in restored["used_segment_ids"]


def test_no_safe_route_when_all_paths_blocked_and_input_validation(
    tmp_path: Path, monkeypatch
) -> None:
    """Returns meaningful error when all escape edges are blocked or inputs are invalid."""
    with _make_client(tmp_path, monkeypatch) as client:
        # Block all remaining open segments incident to N_EAST (SEG-05, SEG-07; SEG-06 already blocked)
        # and start at N_EAST (28.6348, 77.2465) while requiring 100 beds (Eastside has 18)
        for seg_id in ("SEG-05", "SEG-07"):
            h = client.post(
                "/api/hazards",
                json={
                    "hazard_type": "blocked_bridge",
                    "latitude": 28.6348,
                    "longitude": 77.2465,
                    "severity": "critical",
                    "description": f"Blocking {seg_id} for isolation test.",
                    "road_segment_id": seg_id,
                },
            ).json()
            assert client.post(f"/api/hazards/{h['id']}/verify").status_code == 200

        isolated_resp = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3675,
                "start_longitude": 75.1460,
                "required_beds": 50,
                "travel_mode": "walking",
            },
        )
        assert isolated_resp.status_code == 404
        assert "No safe route exists" in isolated_resp.json()["detail"]

        # Invalid latitude (> 90)
        assert (
            client.post(
                "/api/routes/calculate",
                json={"start_latitude": 95.0, "start_longitude": 77.2},
            ).status_code
            == 422
        )

        # Coordinates outside synthetic network coverage
        out_of_area = client.post(
            "/api/routes/calculate",
            json={"start_latitude": 40.7128, "start_longitude": -74.0060},
        )
        assert out_of_area.status_code == 422
        assert "outside the synthetic demonstration road network" in out_of_area.json()["detail"]

        # Invalid travel_mode and required_beds
        assert (
            client.post(
                "/api/routes/calculate",
                json={
                    "start_latitude": 28.63,
                    "start_longitude": 77.22,
                    "travel_mode": "helicopter",
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/routes/calculate",
                json={
                    "start_latitude": 28.63,
                    "start_longitude": 77.22,
                    "required_beds": 0,
                },
            ).status_code
            == 422
        )
