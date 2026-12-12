# ROUTING ALGORITHM DOCUMENTATION — BYTEFORGE

## Core Engine (`algorithms/routing/`)

- **`RoadGraph` (`graph.py`)**: Directed/bidirectional weighted adjacency list supporting `blocked=True` edge exclusion.
- **Dijkstra (`dijkstra.py`)**: `best_first_search()` with zero heuristic (`h(n) = 0`).
- **A\* (`astar.py`)**: `best_first_search()` with admissible heuristic. In `routing_service.py`, `(lat, lng)` coordinates are projected to local planar kilometers around Hubballi `(15.3647, 75.1240)`, and `h(n) = 0.99 * (60 / mode_speed_kmh) * hypot(dx, dy)` guarantees admissibility and consistency.

## Travel Modes & Safety Rules

- **Vehicle (`36.0 km/h`)** and **Pedestrian (`4.8 km/h`)** with road condition multipliers (`clear: 1.0`, `arterial: 1.0`, `elevated: 1.02`, `bridge_deck: 1.05`, `underpass: 1.10`, `low_lying: 1.15`).
- Only `open` shelters with `available_beds >= required_beds` are eligible destinations.
- Only `verified` hazards explicitly linked to a `road_segment_id` block road segments; `pending`, `rejected`, and `cleared` reports never block routes.
- When `verify_hazard()` or `clear_hazard()` updates a linked segment, `notify_hazard_status_changed()` automatically recalculates affected tracked routes.
