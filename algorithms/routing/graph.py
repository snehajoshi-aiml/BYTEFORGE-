"""Graph primitives for weighted road networks with blockable edges."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Node:
    """Represents a junction or shelter point in 2D coordinate space."""

    node_id: str
    x: float = 0.0
    y: float = 0.0

    def __post_init__(self) -> None:
        if not self.node_id:
            raise ValueError("node_id must be a non-empty string")
        if not (math.isfinite(self.x) and math.isfinite(self.y)):
            raise ValueError("Node coordinates x and y must be finite numbers")


@dataclass(frozen=True, slots=True)
class RoadEdge:
    """Represents a directed weighted road segment between two nodes."""

    source: str
    target: str
    weight: float
    blocked: bool = False

    def __post_init__(self) -> None:
        if not math.isfinite(self.weight) or self.weight < 0:
            raise ValueError("RoadEdge weight must be a finite non-negative number")


@dataclass(frozen=True, slots=True)
class RouteResult:
    """Result returned by shortest-path routing algorithms."""

    found: bool
    path: tuple[str, ...]
    total_cost: float | None
    visited_nodes: int


class RoadGraph:
    """Weighted road network supporting blocked road segments."""

    def __init__(self) -> None:
        self._nodes: dict[str, Node] = {}
        self._adjacency: dict[str, list[RoadEdge]] = {}

    def add_node(self, node_id: str, x: float = 0.0, y: float = 0.0) -> Node:
        """Register or update a node in the graph."""
        node = Node(node_id=node_id, x=x, y=y)
        self._nodes[node_id] = node
        self._adjacency.setdefault(node_id, [])
        return node

    def add_edge(
        self,
        source: str,
        target: str,
        weight: float,
        *,
        blocked: bool = False,
        bidirectional: bool = True,
    ) -> None:
        """Add a weighted road segment (bidirectional by default) between existing nodes."""
        self.get_node(source)
        self.get_node(target)

        self._adjacency[source].append(
            RoadEdge(source=source, target=target, weight=weight, blocked=blocked)
        )
        if bidirectional and source != target:
            self._adjacency[target].append(
                RoadEdge(source=target, target=source, weight=weight, blocked=blocked)
            )

    def set_road_blocked(
        self,
        source: str,
        target: str,
        blocked: bool = True,
        *,
        bidirectional: bool = True,
    ) -> int:
        """Update the blocked flag on matching road edges and return the updated count."""
        self.get_node(source)
        self.get_node(target)

        updated = self._update_directed_edges(source, target, blocked)
        if bidirectional and source != target:
            updated += self._update_directed_edges(target, source, blocked)
        return updated

    def _update_directed_edges(self, source: str, target: str, blocked: bool) -> int:
        edges = self._adjacency[source]
        updated = 0
        for index, edge in enumerate(edges):
            if edge.target == target:
                edges[index] = RoadEdge(
                    source=edge.source,
                    target=edge.target,
                    weight=edge.weight,
                    blocked=blocked,
                )
                updated += 1
        return updated

    def get_node(self, node_id: str) -> Node:
        """Return the Node for node_id or raise ValueError if absent."""
        node = self._nodes.get(node_id)
        if node is None:
            raise ValueError(f"Unknown node: {node_id!r}")
        return node

    def has_node(self, node_id: str) -> bool:
        """Return True if node_id exists in the graph."""
        return node_id in self._nodes

    def neighbors(self, node_id: str, *, include_blocked: bool = False) -> tuple[RoadEdge, ...]:
        """Return outgoing edges for node_id, excluding blocked roads by default."""
        self.get_node(node_id)
        edges = self._adjacency[node_id]
        if include_blocked:
            return tuple(edges)
        return tuple(edge for edge in edges if not edge.blocked)

    @property
    def node_ids(self) -> tuple[str, ...]:
        """Return all registered node IDs."""
        return tuple(self._nodes.keys())
