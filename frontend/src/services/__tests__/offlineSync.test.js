import { IDBFactory } from 'fake-indexeddb'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { closeAndResetOfflineDbForTests } from '../offlineDb'
import {
  SNAPSHOT_KEYS,
  cacheEmergencyContactsSnapshot,
  cacheHazardsSnapshot,
  cacheRoadNetworkSnapshot,
  cacheSheltersAndResources,
  clearSynchronizedHazardReports,
  enqueueOfflineHazardReport,
  listQueuedHazardReports,
  loadCachedOperationsData,
  saveSnapshotIfNewer,
  syncQueuedHazardReports,
} from '../syncService'

describe('IndexedDB offline caching and synchronization service', () => {
  beforeEach(async () => {
    await closeAndResetOfflineDbForTests()
    globalThis.indexedDB = new IDBFactory()
  })

  it('caches shelters, resources, hazards, road network, and emergency contacts in IndexedDB', async () => {
    const sampleShelters = [
      {
        id: 1,
        name: 'North Ridge Relief (Demo)',
        total_beds: 180,
        occupied_beds: 40,
        available_beds: 140,
        operational_status: 'open',
        last_updated: '2026-12-12T10:00:00Z',
        resources: {
          food_units: 500,
          water_liters: 1200,
          medical_kits: 35,
          last_updated: '2026-12-12T10:00:00Z',
        },
      },
    ]
    const sampleHazards = [
      {
        id: 1,
        title: 'Riverfront Flooding (Demo)',
        hazard_type: 'flooded_road',
        severity: 'critical',
        status: 'verified',
        updated_at: '2026-12-12T10:05:00Z',
      },
    ]
    const sampleNetwork = {
      is_demo: true,
      nodes: [{ id: 'N_NW', name: 'North Hub', latitude: 28.64, longitude: 77.21 }],
      segments: [
        {
          id: 'SEG-03',
          name: 'Riverfront Underpass (Demo)',
          blocked: true,
        },
      ],
    }
    const sampleContacts = [
      {
        id: 1,
        agency_name: 'Regional Flood Coordination Desk (Demo)',
        phone: '+1-555-0101',
        channel: 'Demo VHF Ch. 16',
        is_demo: true,
      },
    ]

    await cacheSheltersAndResources(sampleShelters, '2026-12-12T10:00:00Z')
    await cacheHazardsSnapshot(sampleHazards, '2026-12-12T10:05:00Z')
    await cacheRoadNetworkSnapshot(sampleNetwork, '2026-12-12T10:06:00Z')
    await cacheEmergencyContactsSnapshot(sampleContacts, '2026-12-12T10:07:00Z')

    const cached = await loadCachedOperationsData()
    expect(cached.hasAnyCache).toBe(true)
    expect(cached.shelters).toHaveLength(1)
    expect(cached.shelters[0].available_beds).toBe(140)
    expect(cached.shelterResources).toEqual([
      expect.objectContaining({
        shelter_id: 1,
        food_units: 500,
        water_liters: 1200,
        medical_kits: 35,
      }),
    ])
    expect(cached.hazards).toHaveLength(1)
    expect(cached.hazards[0].status).toBe('verified')
    expect(cached.roadNetwork.segments[0].blocked).toBe(true)
    expect(cached.contacts[0].phone).toBe('+1-555-0101')
  })

  it('prevents older stale snapshots from overwriting newer server data', async () => {
    await saveSnapshotIfNewer(
      SNAPSHOT_KEYS.HAZARDS,
      [{ id: 2, status: 'verified', updated_at: '2026-12-12T12:00:00Z' }],
      '2026-12-12T12:00:00Z'
    )

    await saveSnapshotIfNewer(
      SNAPSHOT_KEYS.HAZARDS,
      [{ id: 2, status: 'pending', updated_at: '2026-12-12T11:00:00Z' }],
      '2026-12-12T11:00:00Z'
    )

    const cached = await loadCachedOperationsData()
    expect(cached.hazards[0].status).toBe('verified')
  })

  it('queues offline reports, prevents duplicates, and syncs on reconnect without auto-verifying', async () => {
    const payload = {
      title: 'Offline Bridge Obstruction (Demo)',
      hazard_type: 'blocked_bridge',
      severity: 'high',
      latitude: 28.6272,
      longitude: 77.2432,
      description: 'Debris blocking bridge deck observed offline.',
      reporter_name: 'Citizen-Offline',
      road_segment_id: 'SEG-06',
      is_demo: true,
    }

    const firstEnqueue = await enqueueOfflineHazardReport(payload)
    expect(firstEnqueue.deduplicated).toBe(false)
    expect(firstEnqueue.record.status).toBe('queued')

    const duplicateEnqueue = await enqueueOfflineHazardReport(payload)
    expect(duplicateEnqueue.deduplicated).toBe(true)

    const queued = await listQueuedHazardReports()
    expect(queued).toHaveLength(1)

    const submitMock = vi.fn().mockResolvedValue({
      id: 42,
      status: 'pending',
    })

    const [firstSync, concurrentSync] = await Promise.all([
      syncQueuedHazardReports({
        submitHazardFn: submitMock,
        isOnlineFn: () => true,
      }),
      syncQueuedHazardReports({
        submitHazardFn: submitMock,
        isOnlineFn: () => true,
      }),
    ])

    expect(firstSync.synchronizedCount).toBe(1)
    expect(concurrentSync.synchronizedCount).toBe(1)
    expect(submitMock).toHaveBeenCalledTimes(1)
    expect(submitMock).toHaveBeenCalledWith(
      expect.objectContaining({
        client_request_id: firstEnqueue.record.client_request_id,
      })
    )

    const afterSync = await listQueuedHazardReports()
    expect(afterSync[0].status).toBe('synchronized')
    expect(afterSync[0].serverHazardId).toBe(42)
    expect(afterSync[0].serverStatus).toBe('pending')

    // Subsequent sync does not re-submit already synchronized items
    const repeatSync = await syncQueuedHazardReports({
      submitHazardFn: submitMock,
      isOnlineFn: () => true,
    })
    expect(repeatSync.totalAttempted).toBe(0)
    expect(submitMock).toHaveBeenCalledTimes(1)

    const clearedCount = await clearSynchronizedHazardReports()
    expect(clearedCount).toBe(1)
    expect(await listQueuedHazardReports()).toHaveLength(0)
  })

  it('preserves failed reports on network failure and retries with same client_request_id', async () => {
    const { record } = await enqueueOfflineHazardReport({
      title: 'Offline Flood Report (Demo)',
      hazard_type: 'flooded_road',
      severity: 'critical',
      latitude: 28.6382,
      longitude: 77.2335,
      description: 'Road completely submerged.',
      reporter_name: 'Anonymous',
      is_demo: true,
    })

    const networkErr = new Error('Failed to fetch')
    networkErr.isNetworkError = true
    const failingSubmit = vi.fn().mockRejectedValue(networkErr)

    const failedResult = await syncQueuedHazardReports({
      submitHazardFn: failingSubmit,
      isOnlineFn: () => true,
    })

    expect(failedResult.failedCount).toBe(1)
    expect(failedResult.skippedOffline).toBe(true)

    const preserved = await listQueuedHazardReports()
    expect(preserved).toHaveLength(1)
    expect(preserved[0].status).toBe('failed')
    expect(preserved[0].retryCount).toBe(1)
    expect(preserved[0].lastError).toContain('Failed to fetch')

    // Reconnection succeeds on retry using identical client_request_id
    const recoveringSubmit = vi.fn().mockResolvedValue({
      id: 99,
      status: 'pending',
    })
    const recoveredResult = await syncQueuedHazardReports({
      submitHazardFn: recoveringSubmit,
      isOnlineFn: () => true,
    })

    expect(recoveredResult.synchronizedCount).toBe(1)
    expect(recoveringSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        client_request_id: record.client_request_id,
      })
    )
    const finalQueue = await listQueuedHazardReports()
    expect(finalQueue[0].status).toBe('synchronized')
    expect(finalQueue[0].serverStatus).toBe('pending')
  })
})
