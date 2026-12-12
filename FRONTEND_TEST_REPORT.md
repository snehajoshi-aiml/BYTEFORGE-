# FRONTEND TEST REPORT — BYTEFORGE

**Test Command:** `cd frontend; npm test` (`vitest run`)  
**Lint Command:** `cd frontend; npm run lint` (`oxlint`)  
**Build Command:** `cd frontend; npm run build` (`vite build`)

## Test Suites

| Test File | Tests | Scope Verified |
| --- | --- | --- |
| `frontend/src/services/__tests__/offlineSync.test.js` | 4 | IndexedDB caching of shelters, resources, hazards, road network & contacts; stale-snapshot guard; offline hazard queueing & duplicate prevention; network failure preservation & retry with same `client_request_id`; concurrent sync lock |
| `frontend/src/components/__tests__/OfflineModeUi.test.jsx` | 3 | `BackendStatusBadge` Online/Offline/Queued pills; `OfflineSyncPanel` outdated-data warning, `QUEUED`/`FAILED` states, demo contacts, disabled sync offline; `HazardReportModal` offline queue mode |
