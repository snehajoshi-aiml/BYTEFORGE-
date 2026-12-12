"""Flood-safe routing engine integrating the algorithms/routing Dijkstra & A* module."""

from __future__ import annotations

import math
import sys
import threading
import uuid
from pathlib import Path

from app.db.database import get_connection, haversine_km, utc_now_iso
from app.schemas.hazard import HazardResponse
from app.schemas.route import (
    RoadNetworkResponse,
    RoadNodeInfo,
    RoadSegmentInfo,
    RouteCalculateRequest,
    RouteCalculationResponse,
    RouteCompareResponse,
    RouteSelectedShelter,
    RouteSegmentStep,
    RoutingAlgorithm,
    TravelMode,
)
from app.services.shelter_service import list_shelters

# Ensure the standalone algorithms package is importable without duplicating its code.
_ALGORITHMS_DIR = Path(__file__).resolve().parents[3] / "algorithms"
if str(_ALGORITHMS_DIR) not in sys.path:
    sys.path.insert(0, str(_ALGORITHMS_DIR))

from routing import Node, RoadGraph, astar_shortest_path, dijkstra_shortest_path  # noqa: E402

_REF_LAT = 15.3647
_REF_LNG = 75.1240
_MAX_COVERAGE_RADIUS_KM = 25.0

_MODE_SPEED_KMH: dict[TravelMode, float] = {
    "walking": 4.8,
    "vehicle": 36.0,
}

_CONDITION_MULTIPLIER: dict[str, float] = {
    "clear": 1.0,
    "arterial": 1.0,
    "elevated": 1.02,
    "bridge_deck": 1.05,
    "underpass": 1.1,
    "low_lying": 1.15,
}


class RouteCalculationError(LookupError):
    """Raised when no safe reachable shelter or valid starting road exists."""


class RouteOutOfCoverageError(ValueError):
    """Raised when starting coordinates fall outside the synthetic network area."""


class TrackedRouteNotFoundError(LookupError):
    """Raised when a tracked route_id is unknown."""


_ACTIVE_ROUTES_LOCK = threading.Lock()
_ACTIVE_ROUTES: dict[str, tuple[RouteCalculateRequest, RouteCalculationResponse | str]] = {}
_MAX_TRACKED_ROUTES = 50


def _to_planar_km(latitude: float, longitude: float) -> tuple[float, float]:
    x_km = (longitude - _REF_LNG) * 111.32 * math.cos(math.radians(_REF_LAT))
    y_km = (latitude - _REF_LAT) * 111.32
    return x_km, y_km


def _segment_travel_cost(distance_km: float, road_condition: str, travel_mode: TravelMode) -> float:
    speed = _MODE_SPEED_KMH[travel_mode]
    multiplier = _CONDITION_MULTIPLIER.get(road_condition, 1.0)
    return (distance_km / speed) * 60.0 * multiplier


def _make_admissible_heuristic(travel_mode: TravelMode):
    """Return an admissible time-cost heuristic bounded below actual segment minutes."""
    min_minutes_per_km = 0.99 * (60.0 / _MODE_SPEED_KMH[travel_mode])

    def heuristic(node: Node, goal: Node) -> float:
        return math.hypot(goal.x - node.x, goal.y - node.y) * min_minutes_per_km

    return heuristic


def get_road_network() -> RoadNetworkResponse:
    """Load synthetic road nodes, segments, and verified-hazard block mappings."""
    with get_connection() as conn:
        node_rows = conn.execute("SELECT * FROM road_nodes ORDER BY id ASC").fetchall()
        seg_rows = conn.execute("SELECT * FROM road_segments ORDER BY id ASC").fetchall()
        # Only verified hazards explicitly linked to a road_segment_id can block roads.
        verified_hazard_rows = conn.execute(
            """
            SELECT id, title, road_segment_id
            FROM hazards
            WHERE status = 'verified' AND road_segment_id IS NOT NULL
            ORDER BY id ASC
            """
        ).fetchall()

    nodes = [
        RoadNodeInfo(
            id=row["id"],
            name=row["name"],
            latitude=row["latitude"],
            longitude=row["longitude"],
        )
        for row in node_rows
    ]
    node_map = {n.id: n for n in nodes}

    hazards_by_segment: dict[str, list[tuple[int, str]]] = {}
    for h_row in verified_hazard_rows:
        hazards_by_segment.setdefault(h_row["road_segment_id"], []).append(
            (int(h_row["id"]), str(h_row["title"]))
        )

    segments: list[RoadSegmentInfo] = []
    for row in seg_rows:
        src = node_map[row["source_node"]]
        dst = node_map[row["target_node"]]
        linked = hazards_by_segment.get(row["id"], [])
        is_blocked = bool(row["base_blocked"]) or len(linked) > 0
        segments.append(
            RoadSegmentInfo(
                id=row["id"],
                name=row["name"],
                source_node=src.id,
                target_node=dst.id,
                source_lat=src.latitude,
                source_lng=src.longitude,
                target_lat=dst.latitude,
                target_lng=dst.longitude,
                coordinates=[[src.latitude, src.longitude], [dst.latitude, dst.longitude]],
                distance_km=row["distance_km"],
                walking_cost=round(
                    _segment_travel_cost(row["distance_km"], row["road_condition"], "walking"),
                    2,
                ),
                vehicle_cost=round(
                    _segment_travel_cost(row["distance_km"], row["road_condition"], "vehicle"),
                    2,
                ),
                road_condition=row["road_condition"],
                accessible=not is_blocked,
                blocked=is_blocked,
                blocking_hazard_ids=[hid for hid, _ in linked],
                blocking_hazard_titles=[title for _, title in linked],
            )
        )

    return RoadNetworkResponse(is_demo=True, nodes=nodes, segments=segments)


def _build_algorithms_graph(
    network: RoadNetworkResponse,
    travel_mode: TravelMode,
) -> tuple[RoadGraph, dict[tuple[str, str], RoadSegmentInfo]]:
    """Construct an algorithms.routing.RoadGraph instance from synthetic road data."""
    graph = RoadGraph()
    for node in network.nodes:
        x_km, y_km = _to_planar_km(node.latitude, node.longitude)
        graph.add_node(node.id, x=x_km, y=y_km)

    segment_lookup: dict[tuple[str, str], RoadSegmentInfo] = {}
    for seg in network.segments:
        weight = _segment_travel_cost(seg.distance_km, seg.road_condition, travel_mode)
        graph.add_edge(
            seg.source_node,
            seg.target_node,
            weight=weight,
            blocked=seg.blocked,
            bidirectional=True,
        )
        if not seg.blocked:
            segment_lookup[(seg.source_node, seg.target_node)] = seg
            segment_lookup[(seg.target_node, seg.source_node)] = seg

    return graph, segment_lookup


def _find_nearest_node(
    latitude: float,
    longitude: float,
    nodes: list[RoadNodeInfo],
) -> tuple[RoadNodeInfo, float]:
    best_node = min(
        nodes,
        key=lambda node: haversine_km(latitude, longitude, node.latitude, node.longitude),
    )
    distance_km = haversine_km(latitude, longitude, best_node.latitude, best_node.longitude)
    return best_node, distance_km


def _run_algorithm(
    algorithm: RoutingAlgorithm,
    graph: RoadGraph,
    start_node: str,
    goal_node: str,
    travel_mode: TravelMode,
):
    if algorithm == "dijkstra":
        return dijkstra_shortest_path(graph, start_node, goal_node)
    return astar_shortest_path(
        graph,
        start_node,
        goal_node,
        heuristic=_make_admissible_heuristic(travel_mode),
    )


def _compute_route_internal(
    request: RouteCalculateRequest,
    *,
    route_id: str | None = None,
    recalculated_from_hazard_change: bool = False,
) -> RouteCalculationResponse:
    network = get_road_network()
    if not network.nodes:
        raise RouteCalculationError("Synthetic road network is empty.")

    start_node, start_snap_km = _find_nearest_node(
        request.start_latitude, request.start_longitude, network.nodes
    )
    if start_snap_km > _MAX_COVERAGE_RADIUS_KM:
        raise RouteOutOfCoverageError(
            "Starting coordinates are outside the synthetic demonstration road network coverage area."
        )

    min_required_beds = request.required_beds if request.required_beds is not None else 1
    all_shelters = list_shelters()
    open_shelters = [s for s in all_shelters if s.operational_status == "open"]
    if not open_shelters:
        raise RouteCalculationError("No open shelters are currently available.")

    eligible_shelters = [
        s for s in open_shelters if s.available_beds >= min_required_beds
    ]
    if not eligible_shelters:
        raise RouteCalculationError(
            f"No open shelter has at least {min_required_beds} available bed(s)."
        )

    graph, segment_lookup = _build_algorithms_graph(network, request.travel_mode)
    node_map = {n.id: n for n in network.nodes}
    start_access_cost = _segment_travel_cost(start_snap_km, "clear", request.travel_mode)

    best_candidate = None
    for shelter in eligible_shelters:
        goal_node, goal_snap_km = _find_nearest_node(
            shelter.latitude, shelter.longitude, network.nodes
        )
        result = _run_algorithm(
            request.algorithm, graph, start_node.id, goal_node.id, request.travel_mode
        )
        if not result.found or result.total_cost is None:
            continue

        goal_access_cost = _segment_travel_cost(goal_snap_km, "clear", request.travel_mode)
        total_cost = result.total_cost + start_access_cost + goal_access_cost
        candidate_key = (total_cost, -shelter.available_beds, shelter.id)

        if best_candidate is None or candidate_key < best_candidate[0]:
            best_candidate = (
                candidate_key,
                shelter,
                goal_node,
                goal_snap_km,
                result,
                total_cost,
            )

    if best_candidate is None:
        raise RouteCalculationError(
            "No safe route exists to any eligible open shelter because verified hazards block all paths."
        )

    _, shelter, goal_node, goal_snap_km, result, total_cost = best_candidate

    # Build step-by-step segments and polyline coordinates
    steps: list[RouteSegmentStep] = []
    used_segment_ids: list[str] = []
    road_distance_km = 0.0

    for u_id, v_id in zip(result.path, result.path[1:]):
        seg = segment_lookup[(u_id, v_id)]
        step_cost = _segment_travel_cost(seg.distance_km, seg.road_condition, request.travel_mode)
        road_distance_km += seg.distance_km
        used_segment_ids.append(seg.id)
        steps.append(
            RouteSegmentStep(
                segment_id=seg.id,
                name=seg.name,
                source_node=u_id,
                target_node=v_id,
                distance_km=round(seg.distance_km, 3),
                travel_cost=round(step_cost, 2),
                road_condition=seg.road_condition,
            )
        )

    route_coordinates: list[list[float]] = [
        [round(request.start_latitude, 6), round(request.start_longitude, 6)]
    ]
    for node_id in result.path:
        node = node_map[node_id]
        coord = [node.latitude, node.longitude]
        if route_coordinates[-1] != coord:
            route_coordinates.append(coord)

    shelter_coord = [shelter.latitude, shelter.longitude]
    if route_coordinates[-1] != shelter_coord:
        route_coordinates.append(shelter_coord)

    total_distance_km = round(start_snap_km + road_distance_km + goal_snap_km, 3)

    blocked_segments = [seg for seg in network.segments if seg.blocked]
    active_blocking_ids = sorted(
        {hid for seg in blocked_segments for hid in seg.blocking_hazard_ids}
    )

    return RouteCalculationResponse(
        route_id=route_id or str(uuid.uuid4()),
        algorithm=request.algorithm,
        travel_mode=request.travel_mode,
        start_coordinates=[request.start_latitude, request.start_longitude],
        snapped_start_node=start_node.id,
        snapped_goal_node=goal_node.id,
        selected_shelter=RouteSelectedShelter(
            id=shelter.id,
            name=shelter.name,
            sector=shelter.sector,
            latitude=shelter.latitude,
            longitude=shelter.longitude,
            total_beds=shelter.total_beds,
            occupied_beds=shelter.occupied_beds,
            available_beds=shelter.available_beds,
            operational_status=shelter.operational_status,
            facilities=shelter.facilities,
        ),
        route_coordinates=route_coordinates,
        node_path=list(result.path),
        used_segment_ids=used_segment_ids,
        segments=steps,
        distance_km=total_distance_km,
        estimated_travel_cost=round(total_cost, 2),
        cost_unit="minutes",
        active_blocking_hazard_ids=active_blocking_ids,
        blocked_segment_ids=[seg.id for seg in blocked_segments],
        recalculated_from_hazard_change=recalculated_from_hazard_change,
        last_recalculated_at=utc_now_iso(),
        is_demo=True,
    )


def calculate_safe_route(request: RouteCalculateRequest) -> RouteCalculationResponse:
    """Calculate a safe route and register it for automatic hazard-change recalculation."""
    response = _compute_route_internal(request)
    with _ACTIVE_ROUTES_LOCK:
        if len(_ACTIVE_ROUTES) >= _MAX_TRACKED_ROUTES:
            oldest_key = next(iter(_ACTIVE_ROUTES))
            del _ACTIVE_ROUTES[oldest_key]
        _ACTIVE_ROUTES[response.route_id] = (request, response)
    return response


def compare_dijkstra_and_astar(request: RouteCalculateRequest) -> RouteCompareResponse:
    """Run both Dijkstra and A* on the same request and compare results."""
    dijkstra_req = request.model_copy(update={"algorithm": "dijkstra"})
    astar_req = request.model_copy(update={"algorithm": "astar"})

    dijkstra_resp = _compute_route_internal(dijkstra_req)
    astar_resp = _compute_route_internal(astar_req)

    network = get_road_network()
    graph, _ = _build_algorithms_graph(network, request.travel_mode)
    d_result = _run_algorithm(
        "dijkstra",
        graph,
        dijkstra_resp.snapped_start_node,
        dijkstra_resp.snapped_goal_node,
        request.travel_mode,
    )
    a_result = _run_algorithm(
        "astar",
        graph,
        astar_resp.snapped_start_node,
        astar_resp.snapped_goal_node,
        request.travel_mode,
    )

    return RouteCompareResponse(
        dijkstra=dijkstra_resp,
        astar=astar_resp,
        dijkstra_visited_nodes=d_result.visited_nodes,
        astar_visited_nodes=a_result.visited_nodes,
        costs_match=math.isclose(
            dijkstra_resp.estimated_travel_cost,
            astar_resp.estimated_travel_cost,
            rel_tol=1e-6,
        ),
    )


def get_tracked_route(route_id: str) -> RouteCalculationResponse:
    """Retrieve a tracked route (reflecting any automatic hazard recalculation)."""
    with _ACTIVE_ROUTES_LOCK:
        entry = _ACTIVE_ROUTES.get(route_id)
    if entry is None:
        raise TrackedRouteNotFoundError(f"Route {route_id} not found")
    _, outcome = entry
    if isinstance(outcome, str):
        raise RouteCalculationError(outcome)
    return outcome


def notify_hazard_status_changed(hazard: HazardResponse) -> list[str]:
    """Automatically recalculate tracked routes affected by a verified or cleared hazard."""
    if hazard.status not in ("verified", "cleared"):
        return []
    if not hazard.road_segment_id:
        return []

    recalculated_ids: list[str] = []
    with _ACTIVE_ROUTES_LOCK:
        tracked_items = list(_ACTIVE_ROUTES.items())

    for route_id, (req, prev_outcome) in tracked_items:
        should_recalc = False
        if isinstance(prev_outcome, str):
            # Previously blocked route may now become reachable when a hazard is cleared.
            should_recalc = hazard.status == "cleared"
        elif hazard.status == "verified":
            should_recalc = hazard.road_segment_id in prev_outcome.used_segment_ids
        elif hazard.status == "cleared":
            should_recalc = (
                hazard.id in prev_outcome.active_blocking_hazard_ids
                or hazard.road_segment_id in prev_outcome.blocked_segment_ids
            )

        if not should_recalc:
            continue

        try:
            updated = _compute_route_internal(
                req,
                route_id=route_id,
                recalculated_from_hazard_change=True,
            )
            with _ACTIVE_ROUTES_LOCK:
                _ACTIVE_ROUTES[route_id] = (req, updated)
        except RouteCalculationError as exc:
            with _ACTIVE_ROUTES_LOCK:
                _ACTIVE_ROUTES[route_id] = (req, str(exc))
        recalculated_ids.append(route_id)

    return recalculated_ids
