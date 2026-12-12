"""Unit tests for Dijkstra and A* routing on a clearly labelled synthetic graph."""

from __future__ import annotations

import math
import pytest

from routing import (
    RoadEdge,
    RoadGraph,
    astar_shortest_path,
    dijkstra_shortest_path,
    euclidean_distance,
)


def build_synthetic_road_graph() -> RoadGraph:
    """Create a small, purely synthetic test graph with planar coordinates.

    All edge weights are >= the Euclidean distance between their endpoints so
    that the default Euclidean A* heuristic remains admissible and consistent.

    Synthetic topology (bidirectional edges unless noted):
        S0 (0, 0) --5.0-- S1 (3, 0) --4.0-- S3 (6, 2) --4.0-- S5 (9, 2)
          |                  |                 |                 |
         6.0                7.0               3.0               3.5
          |                  |                 |                 |
        S2 (1, 4) --4.5-- S4 (5, 4) -----------+-----------------+
                             |
                            8.0 (only connection to S6)
                             |
                           S6 (5, 11)

        S_ISOLATED (20, 20): disconnected node for unreachable destination tests.
    """
    graph = RoadGraph()
    nodes = [
        ("S0", 0.0, 0.0),
        ("S1", 3.0, 0.0),
        ("S2", 1.0, 4.0),
        ("S3", 6.0, 2.0),
        ("S4", 5.0, 4.0),
        ("S5", 9.0, 2.0),
        ("S6", 5.0, 11.0),
        ("S_ISOLATED", 20.0, 20.0),
    ]
    for node_id, x, y in nodes:
        graph.add_node(node_id, x=x, y=y)

    # Synthetic weighted road segments (all weights >= Euclidean distance).
    graph.add_edge("S0", "S1", weight=5.0)
    graph.add_edge("S0", "S2", weight=6.0)
    graph.add_edge("S1", "S3", weight=4.0)
    graph.add_edge("S1", "S4", weight=7.0)
    graph.add_edge("S2", "S4", weight=4.5)
    graph.add_edge("S3", "S4", weight=3.0)
    graph.add_edge("S3", "S5", weight=4.0)
    graph.add_edge("S4", "S5", weight=6.0)
    graph.add_edge("S4", "S6", weight=8.0)

    return graph


def test_dijkstra_finds_shortest_weighted_path() -> None:
    """Dijkstra picks the lowest-weight path rather than fewest hops."""
    graph = build_synthetic_road_graph()

    # S0 -> S1 -> S3 -> S5 = 5 + 4 + 4 = 13.0
    # vs S0 -> S1 -> S4 -> S5 = 5 + 7 + 6 = 18.0
    # vs S0 -> S2 -> S4 -> S5 = 6 + 4.5 + 6 = 16.5
    result = dijkstra_shortest_path(graph, "S0", "S5")

    assert result.found is True
    assert result.path == ("S0", "S1", "S3", "S5")
    assert result.total_cost == pytest.approx(13.0)


def test_astar_matches_dijkstra_optimal_path() -> None:
    """A* finds the same optimal route and cost as Dijkstra on the synthetic graph."""
    graph = build_synthetic_road_graph()

    dijkstra_res = dijkstra_shortest_path(graph, "S0", "S5")
    astar_res = astar_shortest_path(graph, "S0", "S5")

    assert astar_res.found is True
    assert astar_res.path == dijkstra_res.path == ("S0", "S1", "S3", "S5")
    assert astar_res.total_cost == pytest.approx(dijkstra_res.total_cost)
    assert astar_res.visited_nodes <= dijkstra_res.visited_nodes


def test_blocked_road_forces_detour_for_both_algorithms() -> None:
    """Marking a primary road as blocked excludes it and routes via valid detour."""
    graph = build_synthetic_road_graph()
    updated = graph.set_road_blocked("S1", "S3", blocked=True)
    assert updated == 2  # bidirectional road updated in both directions

    # With S1-S3 blocked:
    # S0 -> S2 -> S4 -> S3 -> S5 = 6 + 4.5 + 3 + 4 = 17.5
    # vs S0 -> S2 -> S4 -> S5 = 6 + 4.5 + 6 = 16.5 (best detour)
    dijkstra_res = dijkstra_shortest_path(graph, "S0", "S5")
    astar_res = astar_shortest_path(graph, "S0", "S5")

    assert dijkstra_res.found is True
    assert dijkstra_res.path == ("S0", "S2", "S4", "S5")
    assert dijkstra_res.total_cost == pytest.approx(16.5)

    assert astar_res.found is True
    assert astar_res.path == ("S0", "S2", "S4", "S5")
    assert astar_res.total_cost == pytest.approx(16.5)


def test_initial_blocked_edge_and_unblocking_restores_shortest_path() -> None:
    """Edges created as blocked are excluded until explicitly unblocked."""
    graph = RoadGraph()
    graph.add_node("A", 0.0, 0.0)
    graph.add_node("B", 2.0, 0.0)
    graph.add_node("C", 4.0, 0.0)
    graph.add_edge("A", "C", weight=5.0, blocked=True)
    graph.add_edge("A", "B", weight=4.0)
    graph.add_edge("B", "C", weight=4.0)

    for algo in (dijkstra_shortest_path, astar_shortest_path):
        detour = algo(graph, "A", "C")
        assert detour.found is True
        assert detour.path == ("A", "B", "C")
        assert detour.total_cost == pytest.approx(8.0)

    graph.set_road_blocked("A", "C", blocked=False)

    for algo in (dijkstra_shortest_path, astar_shortest_path):
        direct = algo(graph, "A", "C")
        assert direct.found is True
        assert direct.path == ("A", "C")
        assert direct.total_cost == pytest.approx(5.0)


def test_unreachable_when_only_connecting_road_is_blocked() -> None:
    """Blocking the sole bridge to S6 makes S6 unreachable for both algorithms."""
    graph = build_synthetic_road_graph()
    graph.set_road_blocked("S4", "S6", blocked=True)

    for algo in (dijkstra_shortest_path, astar_shortest_path):
        res = algo(graph, "S0", "S6")
        assert res.found is False
        assert res.path == ()
        assert res.total_cost is None


def test_unreachable_disconnected_node() -> None:
    """Routing to a disconnected node returns found=False and total_cost=None."""
    graph = build_synthetic_road_graph()

    for algo in (dijkstra_shortest_path, astar_shortest_path):
        res = algo(graph, "S0", "S_ISOLATED")
        assert res.found is False
        assert res.path == ()
        assert res.total_cost is None


def test_start_equals_goal_returns_zero_cost() -> None:
    """Routing from a node to itself returns a single-node zero-cost path."""
    graph = build_synthetic_road_graph()

    for algo in (dijkstra_shortest_path, astar_shortest_path):
        res = algo(graph, "S2", "S2")
        assert res.found is True
        assert res.path == ("S2",)
        assert res.total_cost == pytest.approx(0.0)


def test_directed_one_way_road_behavior() -> None:
    """Bidirectional=False enforces one-way road traversal."""
    graph = RoadGraph()
    graph.add_node("X", 0.0, 0.0)
    graph.add_node("Y", 3.0, 0.0)
    graph.add_edge("X", "Y", weight=3.0, bidirectional=False)

    for algo in (dijkstra_shortest_path, astar_shortest_path):
        forward = algo(graph, "X", "Y")
        reverse = algo(graph, "Y", "X")
        assert forward.found is True
        assert forward.path == ("X", "Y")
        assert forward.total_cost == pytest.approx(3.0)
        assert reverse.found is False
        assert reverse.path == ()
        assert reverse.total_cost is None


def test_dijkstra_and_astar_agree_on_all_connected_pairs() -> None:
    """Dijkstra and A* produce identical optimal costs across all connected pairs."""
    graph = build_synthetic_road_graph()
    connected_nodes = ["S0", "S1", "S2", "S3", "S4", "S5", "S6"]

    for start in connected_nodes:
        for goal in connected_nodes:
            d_res = dijkstra_shortest_path(graph, start, goal)
            a_res = astar_shortest_path(graph, start, goal)
            assert d_res.found is True
            assert a_res.found is True
            assert a_res.total_cost == pytest.approx(d_res.total_cost)


def test_validation_errors_and_custom_heuristic() -> None:
    """Invalid nodes, weights, or heuristics raise ValueError."""
    graph = build_synthetic_road_graph()

    with pytest.raises(ValueError, match="Unknown node"):
        dijkstra_shortest_path(graph, "MISSING", "S1")

    with pytest.raises(ValueError, match="Unknown node"):
        astar_shortest_path(graph, "S0", "MISSING")

    with pytest.raises(ValueError, match="non-negative"):
        RoadEdge("S0", "S1", weight=-1.0)

    with pytest.raises(ValueError, match="non-negative"):
        RoadEdge("S0", "S1", weight=math.nan)

    with pytest.raises(ValueError, match="Heuristic"):
        astar_shortest_path(graph, "S0", "S5", heuristic=lambda _a, _b: -2.0)

    # Custom admissible heuristic (scaled Euclidean <= 1.0 * Euclidean)
    scaled_res = astar_shortest_path(
        graph,
        "S0",
        "S5",
        heuristic=lambda a, b: 0.5 * euclidean_distance(a, b),
    )
    assert scaled_res.found is True
    assert scaled_res.total_cost == pytest.approx(13.0)
