from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


def _make_client(tmp_path: Path, monkeypatch) -> TestClient:
    test_db = tmp_path / "test_routes.db"
    monkeypatch.setattr(settings, "database_path", str(test_db))
    return TestClient(create_app())


def _coordinator_headers(client: TestClient) -> dict[str, str]:
    """Authenticate as the demo emergency coordinator."""
    response = client.post(
        "/api/auth/login",
        json={
            "email": "coordinator@byteforge.demo",
            "password": "Coord@123",
        },
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_dijkstra_and_astar_agree_and_select_nearest_open_shelter(
    tmp_path: Path, monkeypatch
) -> None:
    """Both Dijkstra and A* select the optimal open shelter and matching route cost."""
    with _make_client(tmp_path, monkeypatch) as client:
        for mode in ("vehicle", "walking"):
            astar_resp = client.post(
                "/api/routes/calculate",
                json={
                    "start_latitude": 15.3595,
                    "start_longitude": 75.1080,
                    "required_beds": 10,
                    "travel_mode": mode,
                    "algorithm": "astar",
                },
            )
            dijkstra_resp = client.post(
                "/api/routes/calculate",
                json={
                    "start_latitude": 15.3595,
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


def test_excludes_full_and_closed_shelters(
    tmp_path: Path, monkeypatch
) -> None:
    """Starting at a full or closed shelter routes away to the best open shelter."""
    with _make_client(tmp_path, monkeypatch) as client:
        # Start directly at Gokul Road Sports Complex (id=5, status='full').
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

        # Start directly at Deshpande Nagar Municipal Hall (id=6, status='closed').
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


def test_required_bed_capacity_filters_shelters(
    tmp_path: Path, monkeypatch
) -> None:
    """Shelters with insufficient available beds are excluded when required_beds is set."""
    with _make_client(tmp_path, monkeypatch) as client:
        # Start near Unkal Civic; require 120 beds -> Vidyanagar (142).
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

        # Require more beds than any open shelter has -> meaningful 404.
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
        headers = _coordinator_headers(client)

        network = client.get("/api/routes/network").json()
        seg_map = {seg["id"]: seg for seg in network["segments"]}

        # Verified seeded hazards block these segments.
        for seg_id in ("SEG-03", "SEG-06", "SEG-09", "SEG-12"):
            assert seg_map[seg_id]["blocked"] is True

        # Pending, cleared, and rejected hazards do not block these segments.
        for seg_id in ("SEG-11", "SEG-18", "SEG-19", "SEG-10"):
            assert seg_map[seg_id]["blocked"] is False

        # Submit a new pending hazard on SEG-02.
        pending_response = client.post(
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
        )

        assert pending_response.status_code == 201
        pending_hazard = pending_response.json()
        assert pending_hazard["status"] == "pending"

        # Route must still use SEG-02 while the hazard is pending.
        route_before = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3652,
                "start_longitude": 75.0965,
                "travel_mode": "vehicle",
            },
        )

        assert route_before.status_code == 200
        assert "SEG-02" in route_before.json()["used_segment_ids"]

        # Rejecting the hazard keeps SEG-02 open.
        reject_response = client.post(
            f"/api/hazards/{pending_hazard['id']}/reject",
            headers=headers,
        )

        assert reject_response.status_code == 200

        route_after_reject = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3652,
                "start_longitude": 75.0965,
                "travel_mode": "vehicle",
            },
        )

        assert route_after_reject.status_code == 200
        assert "SEG-02" in route_after_reject.json()["used_segment_ids"]


def test_proximity_alone_does_not_block_arbitrary_road(
    tmp_path: Path, monkeypatch
) -> None:
    """Verifying a hazard without road_segment_id does not block roads."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _coordinator_headers(client)

        before_blocked = {
            seg["id"]
            for seg in client.get("/api/routes/network").json()["segments"]
            if seg["blocked"]
        }

        # Coordinate near SEG-08, but road_segment_id is omitted.
        unmapped_response = client.post(
            "/api/hazards",
            json={
                "title": "Sidewalk Hazard Near Civic West (Demo)",
                "hazard_type": "power_line",
                "latitude": 15.3652,
                "longitude": 75.0965,
                "severity": "high",
                "description": "Hazard not mapped to road segment.",
            },
        )

        assert unmapped_response.status_code == 201
        unmapped = unmapped_response.json()

        verify_response = client.post(
            f"/api/hazards/{unmapped['id']}/verify",
            headers=headers,
        )

        assert verify_response.status_code == 200

        after_blocked = {
            seg["id"]
            for seg in client.get("/api/routes/network").json()["segments"]
            if seg["blocked"]
        }

        assert after_blocked == before_blocked


def test_alternative_route_and_automatic_recalculation_on_verify_and_clear(
    tmp_path: Path, monkeypatch
) -> None:
    """Verifying or clearing a hazard automatically recalculates a tracked route."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _coordinator_headers(client)

        initial_resp = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3652,
                "start_longitude": 75.0965,
                "travel_mode": "vehicle",
                "algorithm": "astar",
            },
        )

        assert initial_resp.status_code == 200

        initial = initial_resp.json()
        route_id = initial["route_id"]
        assert "SEG-02" in initial["used_segment_ids"]
        assert initial["recalculated_from_hazard_change"] is False

        # Report a hazard on SEG-02.
        hazard_response = client.post(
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
        )

        assert hazard_response.status_code == 201
        hazard = hazard_response.json()

        # Verify the hazard as coordinator.
        verify_response = client.post(
            f"/api/hazards/{hazard['id']}/verify",
            headers=headers,
        )

        assert verify_response.status_code == 200

        recalculated_response = client.get(f"/api/routes/{route_id}")
        assert recalculated_response.status_code == 200

        recalculated = recalculated_response.json()
        assert recalculated["recalculated_from_hazard_change"] is True
        assert "SEG-02" not in recalculated["used_segment_ids"]
        assert (
            recalculated["estimated_travel_cost"]
            >= initial["estimated_travel_cost"]
        )

        # Clear the hazard -> route recalculates back to using SEG-02.
        clear_response = client.post(
            f"/api/hazards/{hazard['id']}/clear",
            headers=headers,
        )

        assert clear_response.status_code == 200

        restored_response = client.get(f"/api/routes/{route_id}")
        assert restored_response.status_code == 200

        restored = restored_response.json()
        assert restored["recalculated_from_hazard_change"] is True
        assert "SEG-02" in restored["used_segment_ids"]


def test_no_safe_route_when_all_paths_blocked_and_input_validation(
    tmp_path: Path, monkeypatch
) -> None:
    """Returns meaningful error when all roads are blocked or inputs are invalid."""
    with _make_client(tmp_path, monkeypatch) as client:
        headers = _coordinator_headers(client)

        # Block every road segment to guarantee that no safe route exists.
        network_response = client.get("/api/routes/network")
        assert network_response.status_code == 200

        segments = network_response.json()["segments"]
        assert segments, "The demonstration road network must contain segments."

        for segment in segments:
            seg_id = segment["id"]

            hazard_response = client.post(
                "/api/hazards",
                json={
                    "hazard_type": "blocked_bridge",
                    "latitude": 15.3675,
                    "longitude": 75.0965,
                    "severity": "critical",
                    "description": f"Blocking {seg_id} for isolation test.",
                    "road_segment_id": seg_id,
                },
            )

            assert hazard_response.status_code == 201
            hazard = hazard_response.json()

            verify_response = client.post(
                f"/api/hazards/{hazard['id']}/verify",
                headers=headers,
            )

            assert verify_response.status_code == 200

        isolated_resp = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3675,
                "start_longitude": 75.0965,
                "required_beds": 50,
                "travel_mode": "walking",
            },
        )

        assert isolated_resp.status_code == 404
        assert "No safe route exists" in isolated_resp.json()["detail"]

        # Invalid latitude (> 90).
        invalid_latitude = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 95.0,
                "start_longitude": 77.2,
            },
        )

        assert invalid_latitude.status_code == 422

        # Coordinates outside synthetic network coverage.
        out_of_area = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 40.7128,
                "start_longitude": -74.0060,
            },
        )

        assert out_of_area.status_code == 422
        assert (
            "outside the synthetic demonstration road network"
            in out_of_area.json()["detail"]
        )

        # Invalid travel_mode.
        invalid_mode = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3647,
                "start_longitude": 75.1240,
                "travel_mode": "helicopter",
            },
        )

        assert invalid_mode.status_code == 422

        # Invalid required_beds.
        invalid_beds = client.post(
            "/api/routes/calculate",
            json={
                "start_latitude": 15.3647,
                "start_longitude": 75.1240,
                "required_beds": 0,
            },
        )

        assert invalid_beds.status_code == 422