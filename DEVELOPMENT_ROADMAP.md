# DEVELOPMENT ROADMAP — BYTEFORGE (PS06)

## Prioritization by Evaluation Weight

1. **Routing Accuracy (30%)** — Hubballi regional road network, 6 hazard categories, mode-specific accessibility, Dijkstra vs A\* comparison UI, and verified auto-rerouting.
2. **Shelter Resources (25%)** — Consistent bed/resource inventory across Hubballi shelters, map, and dashboard.
3. **Hazard Verification & Offline Reliability (20%)** — 6 hazard categories, geolocation support, IndexedDB offline cache, and idempotent queue sync.
4. **Map UI/UX (15%)** — Hubballi map center, geolocation control, sidebar search, severity/route visibility controls, and Operations Dashboard & Alerts view.
5. **Demo Execution (10%)** — End-to-end Hubballi demo script, evaluation readiness matrix, and test reports.

## Execution Plan

- **Step 1**: Migrate synthetic demonstration dataset to **Hubballi, Karnataka** (`15.3647, 75.1240`) with realistic regional shelter, road, hazard, contact, and alert records.
- **Step 2**: Expand hazard categories to all 6 required types (`flooded_road`, `waterlogged_street`, `blocked_bridge`, `power_line`, `damaged_road`, `other_obstruction`) across SQLite, Pydantic, and Leaflet icons/legend.
- **Step 3**: Add browser geolocation ("Use My Location"), sidebar search, severity filter, route visibility toggle, and Dijkstra vs A\* comparison in `RouteNavigatorPanel.jsx`.
- **Step 4**: Add an **Operations Dashboard & Alerts** view consuming `GET /api/dashboard/stats` and `/api/alerts`.
- **Step 5**: Run all backend (`pytest`), algorithm (`pytest`), and frontend (`vitest`, `oxlint`, `vite build`) suites, and generate all required documentation deliverables.
