"""A* shortest-path algorithm for weighted road graphs."""

from __future__ import annotations

import math

from routing._search import HeuristicFn, best_first_search
from routing.graph import Node, RoadGraph, RouteResult


def euclidean_distance(node: Node, goal: Node) -> float:
    """Compute straight-line Euclidean distance between two graph nodes."""
    return math.hypot(goal.x - node.x, goal.y - node.y)


def astar_shortest_path(
    graph: RoadGraph,
    start: str,
    goal: str,
    *,
    heuristic: HeuristicFn | None = None,
) -> RouteResult:
    """Find the lowest-cost path between start and goal using A*.

    Uses Euclidean distance on node ``(x, y)`` coordinates by default, or a
    caller-supplied admissible ``heuristic(node, goal)``. Edges marked as
    ``blocked=True`` are excluded from route calculation.
    """
    heuristic_fn = heuristic if heuristic is not None else euclidean_distance
    return best_first_search(graph, start, goal, heuristic_fn)
