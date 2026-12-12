# OFFLINE SYNC DOCUMENTATION — BYTEFORGE

## IndexedDB Architecture (`byteforge_offline_db`, v1)

- **`snapshots` store (keyPath: `key`)**:
  - `shelters`, `shelter_resources`, `hazards`, `road_network`, `emergency_contacts`
  - Each record stores `{ key, data, cachedAt, sourceUpdatedAt }`.
  - `saveSnapshotIfNewer()` prevents older snapshots from overwriting newer server data.
- **`hazard_queue` store (keyPath: `localId`)**:
  - Stores offline citizen hazard reports with `client_request_id` (UUID), `fingerprint` (deduplication), `status` (`queued` | `syncing` | `synchronized` | `failed`), `retryCount`, and `lastError`.

## Reconnection & Idempotency

1. Browser `online`/`offline` events and `/api/health` checks drive `isOnline`.
2. When offline, cached shelters, resources, hazards, road segments, and emergency contacts remain readable with an explicit outdated-data warning.
3. Offline citizen submissions queue as `queued` (never auto-verified).
4. On reconnection, `syncQueuedHazardReports()` acquires an in-flight lock and submits queued/failed items to `POST /api/hazards` with `client_request_id`.
5. Backend `create_hazard()` checks `idx_hazards_client_request_id` so retries never create duplicate database rows.
