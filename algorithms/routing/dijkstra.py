"""Dijkstra's shortest-path algorithm for weighted road graphs."""

from __future__ import annotations

from routing._search import best_first_search
from routing.graph import Node, RoadGraph, RouteResult


def _zero_heuristic(_node: Node, _goal: Node) -> float:
    return 0.0


def dijkstra_shortest_path(graph: RoadGraph, start: str, goal: str) -> RouteResult:
    """Find the lowest-cost path between start and goal using Dijkstra's algorithm.

    Edges marked as ``blocked=True`` are excluded from route calculation.
    """
    return best_first_search(graph, start, goal, _zero_heuristic)
