"""Shared best-first shortest-path search engine for Dijkstra and A*."""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable

from routing.graph import Node, RoadGraph, RouteResult

HeuristicFn = Callable[[Node, Node], float]


def reconstruct_path(came_from: dict[str, str], start: str, goal: str) -> tuple[str, ...]:
    """Reconstruct the path from start to goal using predecessor pointers."""
    path: list[str] = [goal]
    current = goal
    while current != start:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return tuple(path)


def _validated_heuristic(heuristic_fn: HeuristicFn, node: Node, goal: Node) -> float:
    value = heuristic_fn(node, goal)
    if not math.isfinite(value) or value < 0:
        raise ValueError("Heuristic must return a finite non-negative number")
    return value


def best_first_search(
    graph: RoadGraph,
    start: str,
    goal: str,
    heuristic_fn: HeuristicFn,
) -> RouteResult:
    """Compute a lowest-cost path using a priority queue guided by heuristic_fn.

    Roads marked as blocked are skipped via ``graph.neighbors(..., include_blocked=False)``.
    """
    start_node = graph.get_node(start)
    goal_node = graph.get_node(goal)

    if start == goal:
        return RouteResult(found=True, path=(start,), total_cost=0.0, visited_nodes=1)

    initial_h = _validated_heuristic(heuristic_fn, start_node, goal_node)
    g_scores: dict[str, float] = {start: 0.0}
    came_from: dict[str, str] = {}
    settled: set[str] = set()

    # Heap entries: (f_score, g_score, node_id) for deterministic tie-breaking.
    open_heap: list[tuple[float, float, str]] = [(initial_h, 0.0, start)]

    while open_heap:
        _, current_g, current_id = heapq.heappop(open_heap)

        if current_g > g_scores[current_id]:
            continue

        settled.add(current_id)

        if current_id == goal:
            return RouteResult(
                found=True,
                path=reconstruct_path(came_from, start, goal),
                total_cost=current_g,
                visited_nodes=len(settled),
            )

        for edge in graph.neighbors(current_id, include_blocked=False):
            neighbor_id = edge.target
            tentative_g = current_g + edge.weight
            if tentative_g < g_scores.get(neighbor_id, math.inf):
                g_scores[neighbor_id] = tentative_g
                came_from[neighbor_id] = current_id
                h_score = _validated_heuristic(
                    heuristic_fn, graph.get_node(neighbor_id), goal_node
                )
                f_score = tentative_g + h_score
                heapq.heappush(open_heap, (f_score, tentative_g, neighbor_id))

    return RouteResult(
        found=False,
        path=(),
        total_cost=None,
        visited_nodes=len(settled),
    )
