# BACKEND TEST REPORT — BYTEFORGE

**Test Command:** `cd backend; .\.venv\Scripts\python.exe -m pytest -v`  
**Result:** **26 passed, 1 warning** (`StarletteDeprecationWarning` on `httpx` in `fastapi.testclient`) in `7.36s`.  
**Algorithms Suite:** `cd algorithms; ..\backend\.venv\Scripts\python.exe -m pytest -v` → **10 passed in 0.16s**.

## Coverage Breakdown

| Test File | Tests | Scope Verified |
| --- | --- | --- |
| `backend/tests/test_health.py` | 2 | `/api/health` SQLite `SELECT 1` OK (`200`) and simulated DB failure (`503`) |
| `backend/tests/test_shelters.py` | 5 | Demo seeding, status/search filters, full CRUD lifecycle, `open`/`full`/`closed` transitions, cascade delete, `422`/`404` validation, non-reseeding |
| `backend/tests/test_hazards.py` | 5 | Seeded demo hazards, forced `pending` initial status, `verify`/`reject`/`clear` transitions, `409` invalid transition guards, `422`/`404` validation |
| `backend/tests/test_routes.py` | 7 | Dijkstra & A\* agreement, full/closed shelter exclusion, `required_beds` filtering, verified-only road blocking, proximity non-blocking rule, auto-recalculation on `verify`/`clear`, no-safe-route `404`, out-of-coverage `422` |
| `backend/tests/test_contacts_and_sync.py` | 2 | `/api/contacts` seeded demo contacts, `client_request_id` idempotent hazard submission |
| `backend/tests/test_new_apis.py` | 5 | `/api/shelters/capacity`, `/api/roads` CRUD & `409` hazard conflict, `/api/routes/dijkstra\|astar\|compare`, `/api/alerts` lifecycle, `/api/contacts` CRUD, `/api/dashboard/stats` |
| `algorithms/tests/test_routing.py` | 10 | Weighted shortest path, A\* vs Dijkstra parity, blocked-edge detours, unreachable/disconnected nodes, one-way edges, validation |
