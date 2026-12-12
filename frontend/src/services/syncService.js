import {
  deleteQueueRecord,
  getAllQueueRecords,
  getAllSnapshotRecords,
  getQueueRecord,
  getSnapshotRecord,
  putQueueRecord,
  putSnapshotRecord,
} from './offlineDb'

export const SNAPSHOT_KEYS = {
  SHELTERS: 'shelters',
  SHELTER_RESOURCES: 'shelter_resources',
  HAZARDS: 'hazards',
  ROAD_NETWORK: 'road_network',
  EMERGENCY_CONTACTS: 'emergency_contacts',
}

let activeSyncPromise = null

function generateId() {
  if (typeof globalThis.crypto?.randomUUID === 'function') {
    return globalThis.crypto.randomUUID()
  }
  return `bf-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`
}

function parseTimestampMs(isoString) {
  if (!isoString) return 0
  const parsed = Date.parse(isoString)
  return Number.isFinite(parsed) ? parsed : 0
}

function maxIsoTimestamp(items, fieldNames) {
  let latestMs = 0
  let latestIso = null
  for (const item of items) {
    for (const field of fieldNames) {
      const candidate = item?.[field]
      const ms = parseTimestampMs(candidate)
      if (ms > latestMs) {
        latestMs = ms
        latestIso = candidate
      }
    }
  }
  return latestIso
}

export function isNetworkFailureError(err) {
  if (!err) return false
  if (err.isNetworkError) return true
  if (typeof err.status === 'number' && err.status >= 502) return true
  if (err.name === 'TypeError') return true
  return false
}

/**
 * Persist a server snapshot only if it is not older than an already-stored newer snapshot.
 */
export async function saveSnapshotIfNewer(key, data, sourceUpdatedAt) {
  const nowIso = new Date().toISOString()
  const resolvedSourceTime = sourceUpdatedAt || nowIso
  const existing = await getSnapshotRecord(key)

  if (existing) {
    const existingMs = parseTimestampMs(existing.sourceUpdatedAt || existing.cachedAt)
    const incomingMs = parseTimestampMs(resolvedSourceTime)
    if (incomingMs > 0 && existingMs > 0 && incomingMs < existingMs) {
      return existing
    }
  }

  const record = {
    key,
    data,
    cachedAt: nowIso,
    sourceUpdatedAt: resolvedSourceTime,
  }
  await putSnapshotRecord(record)
  return record
}

export async function cacheSheltersAndResources(shelters, fetchedAt = new Date().toISOString()) {
  const latestShelterUpdate =
    maxIsoTimestamp(shelters, ['last_updated']) || fetchedAt

  const resourcesList = shelters.map((shelter) => ({
    shelter_id: shelter.id,
    shelter_name: shelter.name,
    food_units: shelter.resources?.food_units ?? 0,
    water_liters: shelter.resources?.water_liters ?? 0,
    medical_kits: shelter.resources?.medical_kits ?? 0,
    last_updated: shelter.resources?.last_updated || shelter.last_updated || fetchedAt,
  }))

  const latestResourceUpdate =
    maxIsoTimestamp(resourcesList, ['last_updated']) || latestShelterUpdate

  await saveSnapshotIfNewer(SNAPSHOT_KEYS.SHELTERS, shelters, latestShelterUpdate)
  await saveSnapshotIfNewer(
    SNAPSHOT_KEYS.SHELTER_RESOURCES,
    resourcesList,
    latestResourceUpdate
  )
}

export async function cacheHazardsSnapshot(hazards, fetchedAt = new Date().toISOString()) {
  const latestHazardUpdate =
    maxIsoTimestamp(hazards, ['updated_at', 'created_at']) || fetchedAt
  return saveSnapshotIfNewer(SNAPSHOT_KEYS.HAZARDS, hazards, latestHazardUpdate)
}

export async function cacheRoadNetworkSnapshot(network, fetchedAt = new Date().toISOString()) {
  return saveSnapshotIfNewer(SNAPSHOT_KEYS.ROAD_NETWORK, network, fetchedAt)
}

export async function cacheEmergencyContactsSnapshot(
  contacts,
  fetchedAt = new Date().toISOString()
) {
  return saveSnapshotIfNewer(SNAPSHOT_KEYS.EMERGENCY_CONTACTS, contacts, fetchedAt)
}

export async function loadCachedOperationsData() {
  const records = await getAllSnapshotRecords()
  const byKey = Object.fromEntries(records.map((rec) => [rec.key, rec]))

  const sheltersRec = byKey[SNAPSHOT_KEYS.SHELTERS]
  const resourcesRec = byKey[SNAPSHOT_KEYS.SHELTER_RESOURCES]
  const hazardsRec = byKey[SNAPSHOT_KEYS.HAZARDS]
  const roadRec = byKey[SNAPSHOT_KEYS.ROAD_NETWORK]
  const contactsRec = byKey[SNAPSHOT_KEYS.EMERGENCY_CONTACTS]

  const cachedAtValues = records.map((rec) => rec.cachedAt).filter(Boolean)
  const latestCachedAt =
    cachedAtValues.length > 0
      ? cachedAtValues.reduce((latest, cur) =>
          parseTimestampMs(cur) > parseTimestampMs(latest) ? cur : latest
        )
      : null

  return {
    shelters: sheltersRec?.data || [],
    shelterResources: resourcesRec?.data || [],
    hazards: hazardsRec?.data || [],
    roadNetwork: roadRec?.data || { is_demo: true, nodes: [], segments: [] },
    contacts: contactsRec?.data || [],
    timestamps: {
      shelters: sheltersRec?.cachedAt || null,
      shelterResources: resourcesRec?.cachedAt || null,
      hazards: hazardsRec?.cachedAt || null,
      roadNetwork: roadRec?.cachedAt || null,
      contacts: contactsRec?.cachedAt || null,
      latestCachedAt,
    },
    hasAnyCache: records.length > 0,
  }
}

function buildDedupeFingerprint(payload) {
  return JSON.stringify([
    payload.hazard_type,
    payload.severity,
    Number(payload.latitude).toFixed(4),
    Number(payload.longitude).toFixed(4),
    (payload.description || '').trim().toLowerCase(),
    payload.road_segment_id || '',
  ])
}

/**
 * Save a citizen hazard report into the IndexedDB queue while preventing duplicates.
 */
export async function enqueueOfflineHazardReport(payload) {
  const existingQueue = await getAllQueueRecords()
  const fingerprint = buildDedupeFingerprint(payload)

  const duplicate = existingQueue.find(
    (item) =>
      item.status !== 'synchronized' && item.fingerprint === fingerprint
  )
  if (duplicate) {
    return { record: duplicate, deduplicated: true }
  }

  const nowIso = new Date().toISOString()
  const clientRequestId = payload.client_request_id || generateId()
  const record = {
    localId: generateId(),
    client_request_id: clientRequestId,
    fingerprint,
    payload: {
      ...payload,
      client_request_id: clientRequestId,
    },
    status: 'queued',
    createdAt: nowIso,
    updatedAt: nowIso,
    syncedAt: null,
    serverHazardId: null,
    serverStatus: null,
    retryCount: 0,
    lastError: null,
  }

  await putQueueRecord(record)
  return { record, deduplicated: false }
}

export async function listQueuedHazardReports() {
  const items = await getAllQueueRecords()
  return items.sort(
    (a, b) => parseTimestampMs(b.createdAt) - parseTimestampMs(a.createdAt)
  )
}

export async function removeQueuedHazardReport(localId) {
  await deleteQueueRecord(localId)
}

export async function clearSynchronizedHazardReports() {
  const items = await getAllQueueRecords()
  const synced = items.filter((item) => item.status === 'synchronized')
  await Promise.all(synced.map((item) => deleteQueueRecord(item.localId)))
  return synced.length
}

/**
 * Synchronize queued and failed offline hazard reports sequentially with retry/error safety.
 * Concurrent calls share the active synchronization promise to prevent duplicate submissions.
 */
export function syncQueuedHazardReports({
  submitHazardFn,
  isOnlineFn = () => (typeof navigator !== 'undefined' ? navigator.onLine : true),
  onQueueUpdated,
}) {
  if (activeSyncPromise) {
    return activeSyncPromise
  }

  activeSyncPromise = (async () => {
    const allItems = await listQueuedHazardReports()
    // Process oldest queued/failed items first in FIFO order.
    const pendingItems = [...allItems]
      .filter((item) => item.status === 'queued' || item.status === 'failed')
      .reverse()

    let synchronizedCount = 0
    let failedCount = 0
    let skippedOffline = false

    for (const item of pendingItems) {
      if (!isOnlineFn()) {
        skippedOffline = true
        break
      }

      const freshRecord = await getQueueRecord(item.localId)
      if (!freshRecord || freshRecord.status === 'synchronized') {
        continue
      }

      const syncingRecord = {
        ...freshRecord,
        status: 'syncing',
        updatedAt: new Date().toISOString(),
      }
      await putQueueRecord(syncingRecord)
      if (onQueueUpdated) {
        await onQueueUpdated()
      }

      try {
        const created = await submitHazardFn(syncingRecord.payload)
        const syncedRecord = {
          ...syncingRecord,
          status: 'synchronized',
          updatedAt: new Date().toISOString(),
          syncedAt: new Date().toISOString(),
          serverHazardId: created?.id ?? null,
          serverStatus: created?.status ?? 'pending',
          lastError: null,
        }
        await putQueueRecord(syncedRecord)
        synchronizedCount += 1
      } catch (err) {
        const errorMessage =
          err instanceof Error ? err.message : 'Synchronization request failed'
        const failedRecord = {
          ...syncingRecord,
          status: 'failed',
          updatedAt: new Date().toISOString(),
          retryCount: (syncingRecord.retryCount || 0) + 1,
          lastError: errorMessage,
        }
        await putQueueRecord(failedRecord)
        failedCount += 1

        if (isNetworkFailureError(err)) {
          skippedOffline = true
          break
        }
      }

      if (onQueueUpdated) {
        await onQueueUpdated()
      }
    }

    const updatedQueue = await listQueuedHazardReports()
    if (onQueueUpdated) {
      await onQueueUpdated(updatedQueue)
    }

    return {
      totalAttempted: synchronizedCount + failedCount,
      synchronizedCount,
      failedCount,
      skippedOffline,
      items: updatedQueue,
    }
  })().finally(() => {
    activeSyncPromise = null
  })

  return activeSyncPromise
}
