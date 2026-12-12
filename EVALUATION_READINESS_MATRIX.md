# EVALUATION READINESS MATRIX — HACKIGNITE 1.0 (PS06)

| Criterion (Weight) | Implemented Feature | Evidence | Test Case | Demo Step | Remaining Weakness |
| --- | --- | --- | --- | --- | --- |
| **Routing Accuracy (30%)** | Dijkstra & A\* on Hubballi synthetic graph; verified-only blocking; auto-rerouting | `algorithms/routing/*`, `routing_service.py` | `test_routes.py` (7 tests), `test_routing.py` (10 tests) | Steps 2, 4, 5 | Synthetic 13-node/22-edge graph (not full OSM street graph) |
| **Shelter Resources (25%)** | Shelter CRUD, `/capacity` tracking, food/water/medical inventory, `422` validation | `shelters.py`, `shelter_service.py`, `ShelterManagementPanel.jsx` | `test_shelters.py` (5 tests), `test_new_apis.py` | Steps 1, 6 | Demo role switch is simulated, not production RBAC |
| **Hazard Verification & Offline Reliability (20%)** | `pending`→`verified`/`rejected`/`cleared` workflow; IndexedDB cache + idempotent queue | `hazards.py`, `offlineDb.js`, `syncService.js` | `test_hazards.py` (5 tests), `offlineSync.test.js` (4 tests) | Steps 3, 4, 7, 8 | No Service Worker for full offline page reload |
| **Map UI/UX (15%)** | Leaflet + OSM, 6 hazard types, severity/status icons, geolocation, search, legend, Ops & Alerts | `DisasterMap.jsx`, `DashboardSidebar.jsx`, `OperationsDashboardPanel.jsx` | `OfflineModeUi.test.jsx` (3 tests), `oxlint` (0 errors) | Steps 1, 2, 5 | Uncached OSM raster tiles require internet |
| **Demo Execution (10%)** | End-to-end Hubballi script, live `/api/health`, comparison view | `HACKATHON_DEMO_SCRIPT.md` | Full suite passes | Steps 1–8 | — |
