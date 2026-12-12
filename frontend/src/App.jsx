import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  acknowledgeAlert,
  calculateSafeRoute,
  clearHazard,
  compareRoutingAlgorithms,
  createAlert,
  createHazard,
  createShelter,
  deleteShelter,
  fetchAlerts,
  fetchCurrentUser,
  fetchDashboardStats,
  fetchEmergencyContacts,
  fetchHazards,
  fetchHealthStatus,
  fetchRoadNetwork,
  fetchShelters,
  fetchSosRequests,
  fetchTrackedRoute,
  fetchVolunteers,
  getWebSocketUrl,
  logoutUser,
  rejectHazard,
  resolveAlert,
  setAuthToken,
  updateShelter,
  verifyHazard,
} from './api/client'
import AuthPanel from './components/AuthPanel'
import BackendStatusBadge from './components/BackendStatusBadge'
import SosVolunteerPanel from './components/SosVolunteerPanel'
import DashboardSidebar from './components/DashboardSidebar'
import DisasterMap from './components/DisasterMap'
import HazardManagementPanel from './components/HazardManagementPanel'
import HazardReportModal from './components/HazardReportModal'
import OfflineSyncPanel from './components/OfflineSyncPanel'
import OperationsDashboardPanel from './components/OperationsDashboardPanel'
import ShelterManagementPanel from './components/ShelterManagementPanel'
import { DEMO_MAP_CENTER } from './data/demoOperationsData'
import {
  cacheEmergencyContactsSnapshot,
  cacheHazardsSnapshot,
  cacheRoadNetworkSnapshot,
  cacheSheltersAndResources,
  clearSynchronizedHazardReports,
  enqueueOfflineHazardReport,
  isNetworkFailureError,
  listQueuedHazardReports,
  loadCachedOperationsData,
  removeQueuedHazardReport,
  syncQueuedHazardReports,
} from './services/syncService'
import './App.css'

const INITIAL_VISIBLE_LAYERS = {
  shelters: true,
  flooded_road: true,
  waterlogged_street: true,
  blocked_bridge: true,
  power_line: true,
  damaged_road: true,
  other_obstruction: true,
  road_network: true,
}

const INITIAL_HAZARD_DRAFT = {
  title: '',
  hazard_type: 'flooded_road',
  severity: 'medium',
  latitude: String(DEMO_MAP_CENTER[0]),
  longitude: String(DEMO_MAP_CENTER[1]),
  description: '',
  reporter_name: '',
  road_segment_id: '',
}

const INITIAL_ROUTE_FORM = {
  startLatitude: '15.3652',
  startLongitude: '75.1080',
  requiredBeds: '1',
  travelMode: 'vehicle',
  algorithm: 'astar',
}

function makeClientRequestId() {
  if (typeof globalThis.crypto?.randomUUID === 'function') {
    return globalThis.crypto.randomUUID()
  }
  return `req-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`
}

function App() {
  const [activeView, setActiveView] = useState('map')
  const [browserOnline, setBrowserOnline] = useState(() =>
    typeof navigator !== 'undefined' ? navigator.onLine : true
  )
  const [healthState, setHealthState] = useState({
    status: 'loading',
    data: null,
    error: null,
  })

  // Offline cache & synchronization state
  const [isUsingCachedData, setIsUsingCachedData] = useState(false)
  const [cacheTimestamps, setCacheTimestamps] = useState({
    shelters: null,
    shelterResources: null,
    hazards: null,
    roadNetwork: null,
    contacts: null,
    latestCachedAt: null,
  })
  const [contacts, setContacts] = useState([])
  const [contactsLoading, setContactsLoading] = useState(true)
  const [contactsError, setContactsError] = useState('')
  const [queuedReports, setQueuedReports] = useState([])
  const [queueLoading, setQueueLoading] = useState(true)
  const [isSyncing, setIsSyncing] = useState(false)
  const [syncNotice, setSyncNotice] = useState('')
  const [syncError, setSyncError] = useState('')

  // Shelters state
  const [allShelters, setAllShelters] = useState([])
  const [sheltersLoading, setSheltersLoading] = useState(true)
  const [sheltersError, setSheltersError] = useState('')
  const [filteredShelters, setFilteredShelters] = useState([])
  const [managerLoading, setManagerLoading] = useState(true)
  const [managerError, setManagerError] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')

  // Hazards state
  const [allHazards, setAllHazards] = useState([])
  const [hazardsLoading, setHazardsLoading] = useState(true)
  const [hazardsError, setHazardsError] = useState('')
  const [filteredHazards, setFilteredHazards] = useState([])
  const [hazardManagerLoading, setHazardManagerLoading] = useState(true)
  const [hazardManagerError, setHazardManagerError] = useState('')
  const [hazardStatusFilter, setHazardStatusFilter] = useState('all')
  const [hazardSeverityFilter, setHazardSeverityFilter] = useState('all')
  const [hazardTypeFilter, setHazardTypeFilter] = useState('all')
  const [hazardFeedback, setHazardFeedback] = useState('')

  // Synthetic road network & flood-safe routing state
  const [roadNetwork, setRoadNetwork] = useState({ is_demo: true, nodes: [], segments: [] })
  const [routeForm, setRouteForm] = useState(INITIAL_ROUTE_FORM)
  const [isPickingRouteStart, setIsPickingRouteStart] = useState(false)
  const [isCalculatingRoute, setIsCalculatingRoute] = useState(false)
  const [activeRoute, setActiveRoute] = useState(null)
  const [routeComparison, setRouteComparison] = useState(null)
  const [routeVisible, setRouteVisible] = useState(true)
  const [routeError, setRouteError] = useState('')
  const [routeNotice, setRouteNotice] = useState('')

  // Operations dashboard & alerts state
  const [dashboardStats, setDashboardStats] = useState(null)
  const [alerts, setAlerts] = useState([])
  const [opsLoading, setOpsLoading] = useState(false)
  const [opsError, setOpsError] = useState('')

  // Citizen hazard reporting & map picker state
  const [reportModalOpen, setReportModalOpen] = useState(false)
  const [reportSubmitting, setReportSubmitting] = useState(false)
  const [draftHazardForm, setDraftHazardForm] = useState(INITIAL_HAZARD_DRAFT)
  const [isPickingLocation, setIsPickingLocation] = useState(false)
  const [pickedLocation, setPickedLocation] = useState(null)

  // Map UI state
  const [visibleLayers, setVisibleLayers] = useState(INITIAL_VISIBLE_LAYERS)
  const [selectedItem, setSelectedItem] = useState(null)
  const [resetNonce, setResetNonce] = useState(0)

  const isOnline = browserOnline && healthState.status === 'connected'
  const isOnlineRef = useRef(isOnline)
  useEffect(() => {
    isOnlineRef.current = isOnline
  }, [isOnline])

  const updateCacheTimestampsFromDb = useCallback(async () => {
    try {
      const cached = await loadCachedOperationsData()
      setCacheTimestamps(cached.timestamps)
      return cached
    } catch {
      return null
    }
  }, [])

  const hydrateFromOfflineCache = useCallback(async () => {
    try {
      const cached = await loadCachedOperationsData()
      setCacheTimestamps(cached.timestamps)
      if (cached.hasAnyCache) {
        setAllShelters((prev) => (prev.length > 0 ? prev : cached.shelters))
        setAllHazards((prev) => (prev.length > 0 ? prev : cached.hazards))
        setRoadNetwork((prev) =>
          prev.segments.length > 0 ? prev : cached.roadNetwork
        )
        setContacts((prev) => (prev.length > 0 ? prev : cached.contacts))
        setIsUsingCachedData(true)
      }
      return cached
    } catch {
      return null
    }
  }, [])

  const refreshQueueFromDb = useCallback(async () => {
    try {
      const items = await listQueuedHazardReports()
      setQueuedReports(items)
      return items
    } catch {
      return []
    } finally {
      setQueueLoading(false)
    }
  }, [])

  const refreshAllShelters = useCallback(
    async (signal) => {
      const data = await fetchShelters({}, signal)
      setAllShelters(data)
      setSheltersError('')
      setIsUsingCachedData(false)
      await cacheSheltersAndResources(data).catch(() => {})
      await updateCacheTimestampsFromDb()
      return data
    },
    [updateCacheTimestampsFromDb]
  )

  const refreshFilteredShelters = useCallback(
    async (signal) => {
      const data = await fetchShelters(
        { status: statusFilter, search: searchQuery },
        signal
      )
      setFilteredShelters(data)
      setManagerError('')
      return data
    },
    [statusFilter, searchQuery]
  )

  const refreshAllHazards = useCallback(
    async (signal) => {
      const data = await fetchHazards({}, signal)
      setAllHazards(data)
      setHazardsError('')
      setIsUsingCachedData(false)
      await cacheHazardsSnapshot(data).catch(() => {})
      await updateCacheTimestampsFromDb()
      return data
    },
    [updateCacheTimestampsFromDb]
  )

  const refreshFilteredHazards = useCallback(
    async (signal) => {
      const data = await fetchHazards(
        {
          status: hazardStatusFilter,
          severity: hazardSeverityFilter,
          hazardType: hazardTypeFilter,
        },
        signal
      )
      setFilteredHazards(data)
      setHazardManagerError('')
      return data
    },
    [hazardStatusFilter, hazardSeverityFilter, hazardTypeFilter]
  )

  const refreshRoadNetwork = useCallback(
    async (signal) => {
      const data = await fetchRoadNetwork(signal)
      setRoadNetwork(data)
      await cacheRoadNetworkSnapshot(data).catch(() => {})
      await updateCacheTimestampsFromDb()
      return data
    },
    [updateCacheTimestampsFromDb]
  )

  const refreshContacts = useCallback(
    async (signal) => {
      const data = await fetchEmergencyContacts(signal)
      setContacts(data)
      setContactsError('')
      await cacheEmergencyContactsSnapshot(data).catch(() => {})
      await updateCacheTimestampsFromDb()
      return data
    },
    [updateCacheTimestampsFromDb]
  )

  const refreshOperationsOverview = useCallback(async () => {
    if (!isOnlineRef.current) return
    setOpsLoading(true)
    setOpsError('')
    try {
      const [statsData, alertsData] = await Promise.all([
        fetchDashboardStats(),
        fetchAlerts({}),
      ])
      setDashboardStats(statsData)
      setAlerts(alertsData)
    } catch (err) {
      setOpsError(
        err instanceof Error ? err.message : 'Unable to load operations overview.'
      )
    } finally {
      setOpsLoading(false)
    }
  }, [])

  const refreshAllServerDatasets = useCallback(async () => {
    await Promise.all([
      refreshAllShelters(),
      refreshFilteredShelters(),
      refreshAllHazards(),
      refreshFilteredHazards(),
      refreshRoadNetwork(),
      refreshContacts(),
    ])
  }, [
    refreshAllShelters,
    refreshFilteredShelters,
    refreshAllHazards,
    refreshFilteredHazards,
    refreshRoadNetwork,
    refreshContacts,
  ])

  const runQueueSynchronization = useCallback(async () => {
    if (!isOnlineRef.current) return null
    setIsSyncing(true)
    setSyncError('')
    try {
      const summary = await syncQueuedHazardReports({
        submitHazardFn: createHazard,
        isOnlineFn: () =>
          typeof navigator !== 'undefined' ? navigator.onLine && isOnlineRef.current : true,
        onQueueUpdated: async (items) => {
          if (items) {
            setQueuedReports(items)
          } else {
            await refreshQueueFromDb()
          }
        },
      })

      if (summary.synchronizedCount > 0) {
        setSyncNotice(
          `Synchronized ${summary.synchronizedCount} offline hazard report(s) as Pending (unverified).`
        )
        await Promise.all([
          refreshAllHazards().catch(() => {}),
          refreshFilteredHazards().catch(() => {}),
          refreshRoadNetwork().catch(() => {}),
        ])
      }
      if (summary.failedCount > 0) {
        setSyncError(
          `${summary.failedCount} queued report(s) failed to synchronize and remain safely stored in IndexedDB.`
        )
      }
      return summary
    } catch (err) {
      setSyncError(
        err instanceof Error ? err.message : 'Unable to synchronize offline queue.'
      )
      return null
    } finally {
      setIsSyncing(false)
    }
  }, [refreshQueueFromDb, refreshAllHazards, refreshFilteredHazards, refreshRoadNetwork])

  const checkHealthAndRecover = useCallback(async () => {
    setHealthState({ status: 'loading', data: null, error: null })
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      setBrowserOnline(false)
      setHealthState({
        status: 'error',
        data: null,
        error: 'Browser is offline',
      })
      await hydrateFromOfflineCache()
      return false
    }

    try {
      const data = await fetchHealthStatus()
      setBrowserOnline(true)
      setHealthState({ status: 'connected', data, error: null })
      isOnlineRef.current = true
      await refreshAllServerDatasets().catch(() => {})
      await runQueueSynchronization()
      return true
    } catch (err) {
      setHealthState({
        status: 'error',
        data: null,
        error: err instanceof Error ? err.message : 'Unable to reach backend API',
      })
      await hydrateFromOfflineCache()
      return false
    }
  }, [hydrateFromOfflineCache, refreshAllServerDatasets, runQueueSynchronization])

  // Browser online/offline event listeners
  useEffect(() => {
    const handleOnline = () => {
      setBrowserOnline(true)
      checkHealthAndRecover()
    }
    const handleOffline = () => {
      setBrowserOnline(false)
      setHealthState((prev) => ({
        status: 'error',
        data: null,
        error: prev.error || 'Browser is offline',
      }))
      hydrateFromOfflineCache()
    }

    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
    }
  }, [checkHealthAndRecover, hydrateFromOfflineCache])

  // Initial load: hydrate IndexedDB cache + queue, check health, and sync live data
  useEffect(() => {
    const controller = new AbortController()

    loadCachedOperationsData()
      .then((cached) => {
        if (controller.signal.aborted || !cached) return
        setCacheTimestamps(cached.timestamps)
        if (cached.hasAnyCache) {
          setAllShelters((prev) => (prev.length > 0 ? prev : cached.shelters))
          setAllHazards((prev) => (prev.length > 0 ? prev : cached.hazards))
          setRoadNetwork((prev) =>
            prev.segments.length > 0 ? prev : cached.roadNetwork
          )
          setContacts((prev) => (prev.length > 0 ? prev : cached.contacts))
          setIsUsingCachedData(true)
        }
      })
      .catch(() => {})

    listQueuedHazardReports()
      .then((items) => {
        if (!controller.signal.aborted) {
          setQueuedReports(items)
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!controller.signal.aborted) {
          setQueueLoading(false)
        }
      })

    fetchHealthStatus(controller.signal)
      .then((data) => {
        setHealthState({ status: 'connected', data, error: null })
      })
      .catch((err) => {
        if (err.name === 'AbortError') return
        setHealthState({
          status: 'error',
          data: null,
          error: err instanceof Error ? err.message : 'Unable to reach backend API',
        })
        hydrateFromOfflineCache()
      })

    return () => controller.abort()
  }, [hydrateFromOfflineCache])

  // Auto-sync queued reports whenever connectivity becomes online
  useEffect(() => {
    if (!isOnline) return
    const hasPending = queuedReports.some(
      (item) => item.status === 'queued' || item.status === 'failed'
    )
    if (hasPending && !isSyncing) {
      runQueueSynchronization()
    }
  }, [isOnline, queuedReports, isSyncing, runQueueSynchronization])

  // Fetch initial datasets when online/mounted
  useEffect(() => {
    const controller = new AbortController()

    fetchShelters({}, controller.signal)
      .then((data) => {
        setAllShelters(data)
        setSheltersError('')
        setIsUsingCachedData(false)
        return cacheSheltersAndResources(data).then(() => updateCacheTimestampsFromDb())
      })
      .catch((err) => {
        if (err.name === 'AbortError') return
        if (isNetworkFailureError(err)) {
          hydrateFromOfflineCache().then((cached) => {
            if (!cached?.shelters?.length) {
              setSheltersError('Offline with no cached shelters available.')
            }
          })
        } else {
          setSheltersError(
            err instanceof Error ? err.message : 'Unable to load shelters from backend'
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setSheltersLoading(false)
      })

    fetchHazards({}, controller.signal)
      .then((data) => {
        setAllHazards(data)
        setHazardsError('')
        return cacheHazardsSnapshot(data).then(() => updateCacheTimestampsFromDb())
      })
      .catch((err) => {
        if (err.name === 'AbortError') return
        if (isNetworkFailureError(err)) {
          hydrateFromOfflineCache().then((cached) => {
            if (!cached?.hazards?.length) {
              setHazardsError('Offline with no cached hazards available.')
            }
          })
        } else {
          setHazardsError(
            err instanceof Error ? err.message : 'Unable to load hazards from backend'
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setHazardsLoading(false)
      })

    fetchRoadNetwork(controller.signal)
      .then((data) => {
        setRoadNetwork(data)
        return cacheRoadNetworkSnapshot(data).then(() => updateCacheTimestampsFromDb())
      })
      .catch((err) => {
        if (err.name === 'AbortError') return
        if (isNetworkFailureError(err)) {
          hydrateFromOfflineCache()
        }
      })

    fetchEmergencyContacts(controller.signal)
      .then((data) => {
        setContacts(data)
        setContactsError('')
        return cacheEmergencyContactsSnapshot(data).then(() => updateCacheTimestampsFromDb())
      })
      .catch((err) => {
        if (err.name === 'AbortError') return
        if (isNetworkFailureError(err)) {
          hydrateFromOfflineCache().then((cached) => {
            if (!cached?.contacts?.length) {
              setContactsError('Offline with no cached emergency contacts available.')
            }
          })
        } else {
          setContactsError(
            err instanceof Error ? err.message : 'Unable to load emergency contacts'
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setContactsLoading(false)
      })

    return () => controller.abort()
  }, [hydrateFromOfflineCache, updateCacheTimestampsFromDb])

  // Filtered shelter list (uses backend query when online; cached in-memory filter offline)
  useEffect(() => {
    if (!isOnline) {
      return
    }
    const controller = new AbortController()
    fetchShelters({ status: statusFilter, search: searchQuery }, controller.signal)
      .then((data) => {
        setFilteredShelters(data)
        setManagerError('')
      })
      .catch((err) => {
        if (err.name === 'AbortError') return
        if (!isNetworkFailureError(err)) {
          setManagerError(
            err instanceof Error ? err.message : 'Unable to filter shelters from backend'
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setManagerLoading(false)
      })
    return () => controller.abort()
  }, [isOnline, statusFilter, searchQuery])

  // Filtered hazard list (uses backend query when online; cached in-memory filter offline)
  useEffect(() => {
    if (!isOnline) {
      return
    }
    const controller = new AbortController()
    fetchHazards(
      {
        status: hazardStatusFilter,
        severity: hazardSeverityFilter,
        hazardType: hazardTypeFilter,
      },
      controller.signal
    )
      .then((data) => {
        setFilteredHazards(data)
        setHazardManagerError('')
      })
      .catch((err) => {
        if (err.name === 'AbortError') return
        if (!isNetworkFailureError(err)) {
          setHazardManagerError(
            err instanceof Error ? err.message : 'Unable to filter hazards from backend'
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setHazardManagerLoading(false)
      })
    return () => controller.abort()
  }, [isOnline, hazardStatusFilter, hazardSeverityFilter, hazardTypeFilter])

  const displayedShelters = useMemo(() => {
    if (isOnline && filteredShelters.length >= 0 && !managerLoading) {
      return filteredShelters
    }
    const needle = searchQuery.trim().toLowerCase()
    return allShelters.filter((s) => {
      if (statusFilter !== 'all' && s.operational_status !== statusFilter) return false
      if (
        needle &&
        !s.name.toLowerCase().includes(needle) &&
        !(s.sector || '').toLowerCase().includes(needle)
      ) {
        return false
      }
      return true
    })
  }, [isOnline, filteredShelters, managerLoading, allShelters, statusFilter, searchQuery])

  const displayedHazards = useMemo(() => {
    if (isOnline && filteredHazards.length >= 0 && !hazardManagerLoading) {
      return filteredHazards
    }
    return allHazards.filter((h) => {
      if (hazardStatusFilter !== 'all' && h.status !== hazardStatusFilter) return false
      if (hazardSeverityFilter !== 'all' && h.severity !== hazardSeverityFilter) return false
      if (hazardTypeFilter !== 'all' && h.hazard_type !== hazardTypeFilter) return false
      return true
    })
  }, [
    isOnline,
    filteredHazards,
    hazardManagerLoading,
    allHazards,
    hazardStatusFilter,
    hazardSeverityFilter,
    hazardTypeFilter,
  ])

  const buildRoutePayload = useCallback((formState) => {
    const startLatitude = Number(formState.startLatitude)
    const startLongitude = Number(formState.startLongitude)
    const parsedBeds = formState.requiredBeds
      ? Number.parseInt(formState.requiredBeds, 10)
      : 1

    if (!Number.isFinite(startLatitude) || startLatitude < -90 || startLatitude > 90) {
      throw new Error('Starting latitude must be a valid number between -90 and 90.')
    }
    if (!Number.isFinite(startLongitude) || startLongitude < -180 || startLongitude > 180) {
      throw new Error('Starting longitude must be a valid number between -180 and 180.')
    }
    if (!Number.isInteger(parsedBeds) || parsedBeds < 1) {
      throw new Error('Required beds must be a whole number of at least 1.')
    }

    return {
      start_latitude: startLatitude,
      start_longitude: startLongitude,
      required_beds: parsedBeds,
      travel_mode: formState.travelMode,
      algorithm: formState.algorithm,
    }
  }, [])

  const runRouteCalculation = useCallback(
    async (customNotice = '') => {
      if (!isOnlineRef.current) {
        setRouteNotice('')
        setRouteError(
          'Offline Mode: Route calculation requires the FastAPI backend. Cached blocked roads and shelters remain visible on the map.'
        )
        return null
      }

      setRouteError('')
      setRouteNotice(customNotice)
      setIsCalculatingRoute(true)
      try {
        const payload = buildRoutePayload(routeForm)
        const result = await calculateSafeRoute(payload)
        setActiveRoute(result)
        setRouteVisible(true)
        setIsPickingRouteStart(false)
        return result
      } catch (err) {
        if (isNetworkFailureError(err)) {
          setHealthState({
            status: 'error',
            data: null,
            error: err.message,
          })
        }
        setActiveRoute(null)
        setRouteError(
          err instanceof Error ? err.message : 'Unable to calculate a safe route.'
        )
        return null
      } finally {
        setIsCalculatingRoute(false)
      }
    },
    [buildRoutePayload, routeForm]
  )

  const handleCompareAlgorithms = useCallback(async () => {
    if (!isOnlineRef.current) {
      setRouteError('Offline Mode: Algorithm comparison requires FastAPI backend.')
      return
    }
    setRouteError('')
    setIsCalculatingRoute(true)
    try {
      const payload = buildRoutePayload(routeForm)
      const comparison = await compareRoutingAlgorithms(payload)
      setRouteComparison(comparison)
      setActiveRoute(
        routeForm.algorithm === 'dijkstra' ? comparison.dijkstra : comparison.astar
      )
      setRouteVisible(true)
      setRouteNotice('Compared Dijkstra and A* on the Hubballi synthetic road network.')
    } catch (err) {
      setRouteError(
        err instanceof Error ? err.message : 'Unable to compare routing algorithms.'
      )
    } finally {
      setIsCalculatingRoute(false)
    }
  }, [buildRoutePayload, routeForm])

  const syncActiveRouteAfterHazardChange = useCallback(
    async (updatedHazard) => {
      if (!activeRoute?.route_id) return
      try {
        const refreshed = await fetchTrackedRoute(activeRoute.route_id)
        if (
          refreshed.last_recalculated_at !== activeRoute.last_recalculated_at ||
          refreshed.recalculated_from_hazard_change
        ) {
          setActiveRoute(refreshed)
          setRouteError('')
          setRouteNotice(
            `Route automatically recalculated after hazard "${updatedHazard.title}" became ${updatedHazard.status}.`
          )
        }
      } catch (err) {
        setActiveRoute(null)
        setRouteNotice('')
        setRouteError(
          err instanceof Error
            ? err.message
            : 'No safe route remains after recent verified hazard update.'
        )
      }
    },
    [activeRoute]
  )

  const syncSheltersAfterMutation = useCallback(async () => {
    await Promise.all([refreshAllShelters(), refreshFilteredShelters()])
  }, [refreshAllShelters, refreshFilteredShelters])

  const syncHazardsAfterMutation = useCallback(async () => {
    await Promise.all([
      refreshAllHazards(),
      refreshFilteredHazards(),
      refreshRoadNetwork(),
    ])
  }, [refreshAllHazards, refreshFilteredHazards, refreshRoadNetwork])

  const handleManualShelterRefresh = useCallback(async () => {
    setManagerLoading(true)
    try {
      await syncSheltersAfterMutation()
    } catch (err) {
      setManagerError(
        err instanceof Error ? err.message : 'Unable to refresh shelters from backend'
      )
    } finally {
      setManagerLoading(false)
    }
  }, [syncSheltersAfterMutation])

  const handleManualHazardRefresh = useCallback(async () => {
    setHazardManagerLoading(true)
    try {
      await syncHazardsAfterMutation()
    } catch (err) {
      setHazardManagerError(
        err instanceof Error ? err.message : 'Unable to refresh hazards from backend'
      )
    } finally {
      setHazardManagerLoading(false)
    }
  }, [syncHazardsAfterMutation])

  const handleCreateShelter = useCallback(
    async (payload) => {
      const created = await createShelter(payload)
      await syncSheltersAfterMutation()
      return created
    },
    [syncSheltersAfterMutation]
  )

  const handleUpdateShelter = useCallback(
    async (id, payload) => {
      const updated = await updateShelter(id, payload)
      await syncSheltersAfterMutation()
      setSelectedItem((prev) =>
        prev?.kind === 'shelter' && prev?.id === id
          ? { kind: 'shelter', ...updated }
          : prev
      )
      if (activeRoute) {
        await runRouteCalculation('Route updated after shelter capacity/status change.')
      }
      return updated
    },
    [syncSheltersAfterMutation, activeRoute, runRouteCalculation]
  )

  const handleDeleteShelter = useCallback(
    async (id) => {
      await deleteShelter(id)
      await syncSheltersAfterMutation()
      setSelectedItem((prev) =>
        prev?.kind === 'shelter' && prev?.id === id ? null : prev
      )
      if (activeRoute?.selected_shelter?.id === id) {
        await runRouteCalculation('Route recalculated after selected shelter removal.')
      }
    },
    [syncSheltersAfterMutation, activeRoute, runRouteCalculation]
  )

  const handleSubmitHazardReport = useCallback(
    async (payload) => {
      setReportSubmitting(true)
      const requestPayload = {
        ...payload,
        client_request_id: makeClientRequestId(),
      }

      try {
        if (!isOnlineRef.current) {
          const { deduplicated } = await enqueueOfflineHazardReport(requestPayload)
          await refreshQueueFromDb()
          setReportModalOpen(false)
          setPickedLocation(null)
          setDraftHazardForm(INITIAL_HAZARD_DRAFT)
          setSyncNotice(
            deduplicated
              ? 'Matching report is already queued in IndexedDB (duplicate prevented).'
              : 'Offline report saved to IndexedDB queue. It will sync automatically as Pending when connectivity returns.'
          )
          setHazardFeedback(
            deduplicated
              ? 'Offline duplicate prevented: identical report is already queued in IndexedDB.'
              : 'Saved offline to IndexedDB queue as QUEUED (unverified). It will submit as Pending when online.'
          )
          setActiveView('offline')
          return null
        }

        try {
          const created = await createHazard(requestPayload)
          await syncHazardsAfterMutation()
          setReportModalOpen(false)
          setPickedLocation(null)
          setDraftHazardForm(INITIAL_HAZARD_DRAFT)
          setHazardFeedback(
            `Hazard report #${created.id} ("${created.title}") submitted as PENDING (unverified). It will not affect routing until verified.`
          )
          setActiveView('hazards')
          return created
        } catch (err) {
          if (isNetworkFailureError(err)) {
            setHealthState({
              status: 'error',
              data: null,
              error: err.message,
            })
            const { deduplicated } = await enqueueOfflineHazardReport(requestPayload)
            await refreshQueueFromDb()
            setReportModalOpen(false)
            setPickedLocation(null)
            setDraftHazardForm(INITIAL_HAZARD_DRAFT)
            setSyncNotice(
              deduplicated
                ? 'Connection lost — matching report already queued in IndexedDB.'
                : 'Connection lost during submission — report safely queued in IndexedDB for automatic sync.'
            )
            setActiveView('offline')
            return null
          }
          throw err
        }
      } finally {
        setReportSubmitting(false)
      }
    },
    [refreshQueueFromDb, syncHazardsAfterMutation]
  )

  const handleVerifyHazard = useCallback(
    async (id, actionPayload) => {
      const updated = await verifyHazard(id, actionPayload)
      await syncHazardsAfterMutation()
      setSelectedItem((prev) =>
        prev?.kind === 'hazard' && prev?.id === id
          ? { kind: 'hazard', ...updated }
          : prev
      )
      await syncActiveRouteAfterHazardChange(updated)
      setHazardFeedback(
        `Hazard #${updated.id} ("${updated.title}") verified and marked active for routing.`
      )
      return updated
    },
    [syncHazardsAfterMutation, syncActiveRouteAfterHazardChange]
  )

  const handleRejectHazard = useCallback(
    async (id, actionPayload) => {
      const updated = await rejectHazard(id, actionPayload)
      await syncHazardsAfterMutation()
      setSelectedItem((prev) =>
        prev?.kind === 'hazard' && prev?.id === id ? null : prev
      )
      setHazardFeedback(
        `Hazard #${updated.id} ("${updated.title}") rejected and excluded from routing.`
      )
      return updated
    },
    [syncHazardsAfterMutation]
  )

  const handleClearHazard = useCallback(
    async (id, actionPayload) => {
      const updated = await clearHazard(id, actionPayload)
      await syncHazardsAfterMutation()
      setSelectedItem((prev) =>
        prev?.kind === 'hazard' && prev?.id === id
          ? { kind: 'hazard', ...updated }
          : prev
      )
      await syncActiveRouteAfterHazardChange(updated)
      setHazardFeedback(
        `Hazard #${updated.id} ("${updated.title}") marked cleared and removed from active routing.`
      )
      return updated
    },
    [syncHazardsAfterMutation, syncActiveRouteAfterHazardChange]
  )

  const handleToggleLayer = useCallback((layerKey) => {
    setVisibleLayers((prev) => ({
      ...prev,
      [layerKey]: !prev[layerKey],
    }))
  }, [])

  const handleResetView = useCallback(() => {
    setSelectedItem(null)
    setResetNonce((prev) => prev + 1)
  }, [])

  const handleViewShelterOnMap = useCallback((shelter) => {
    setIsPickingLocation(false)
    setIsPickingRouteStart(false)
    setVisibleLayers((prev) => ({ ...prev, shelters: true }))
    setSelectedItem({ kind: 'shelter', ...shelter })
    setActiveView('map')
  }, [])

  const handleViewHazardOnMap = useCallback((hazard) => {
    setIsPickingLocation(false)
    setIsPickingRouteStart(false)
    setVisibleLayers((prev) => ({ ...prev, [hazard.hazard_type]: true }))
    setSelectedItem({ kind: 'hazard', ...hazard })
    setActiveView('map')
  }, [])

  const handleOpenReportModal = useCallback(() => {
    setIsPickingLocation(false)
    setIsPickingRouteStart(false)
    setReportModalOpen(true)
  }, [])

  const handleStartPickOnMap = useCallback(() => {
    setReportModalOpen(false)
    setIsPickingRouteStart(false)
    setIsPickingLocation(true)
    setActiveView('map')
  }, [])

  const handleMapLocationPicked = useCallback(({ latitude, longitude }) => {
    setPickedLocation({ latitude, longitude })
    setDraftHazardForm((prev) => ({
      ...prev,
      latitude: String(latitude),
      longitude: String(longitude),
    }))
    setIsPickingLocation(false)
    setReportModalOpen(true)
  }, [])

  const handleCancelPickingLocation = useCallback(() => {
    setIsPickingLocation(false)
    setReportModalOpen(true)
  }, [])

  const handleStartPickRouteStart = useCallback(() => {
    setIsPickingLocation(false)
    setIsPickingRouteStart(true)
    setActiveView('map')
  }, [])

  const handleRouteStartPicked = useCallback(({ latitude, longitude }) => {
    setRouteForm((prev) => ({
      ...prev,
      startLatitude: String(latitude),
      startLongitude: String(longitude),
    }))
    setIsPickingRouteStart(false)
    setRouteNotice('Starting coordinates updated from map selection.')
  }, [])

  const routeStartPreview = useMemo(() => {
    const lat = Number(routeForm.startLatitude)
    const lng = Number(routeForm.startLongitude)
    if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null
    return [lat, lng]
  }, [routeForm.startLatitude, routeForm.startLongitude])

  const pendingQueueCount = queuedReports.filter(
    (item) => item.status === 'queued' || item.status === 'failed'
  ).length

  const [authUser, setAuthUser] = useState(null)
  const [authTokenState, setAuthTokenState] = useState(() => {
    const stored =
      window.localStorage.getItem('byteforge_auth_token') ||
      window.sessionStorage.getItem('byteforge_auth_token')
    if (stored) setAuthToken(stored)
    return stored || null
  })
  const [authChecking, setAuthChecking] = useState(() => Boolean(authTokenState))
  const [routePath, setRoutePath] = useState(() => window.location.pathname || '/')
  const [wsStatus, setWsStatus] = useState('disconnected')
  const [sosRequests, setSosRequests] = useState([])
  const [volunteers, setVolunteers] = useState([])
  const seenEventIdsRef = useRef(new Set())

  const refreshSosAndVolunteers = useCallback(async () => {
    if (!authTokenState) return
    try {
      const [sosData, volData] = await Promise.all([
        fetchSosRequests(),
        fetchVolunteers(),
      ])
      setSosRequests(Array.isArray(sosData) ? sosData : [])
      setVolunteers(Array.isArray(volData) ? volData : [])
    } catch {
      // Ignore transient errors when offline or unauthenticated
    }
  }, [authTokenState])

  useEffect(() => {
    const handlePopState = () => {
      setRoutePath(window.location.pathname || '/')
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  const navigateTo = useCallback((path) => {
    if (window.location.pathname !== path) {
      window.history.pushState({}, '', path)
    }
    setRoutePath(path)
  }, [])

  useEffect(() => {
    if (!authTokenState) {
      if (window.location.pathname !== '/login' && window.location.pathname !== '/register') {
        window.history.replaceState({}, '', '/login')
      }
      return
    }
    let active = true
    setAuthToken(authTokenState)
    fetchCurrentUser()
      .then((user) => {
        if (!active) return
        setAuthUser(user)
        setAuthChecking(false)
        if (routePath === '/' || routePath === '/login' || routePath === '/register') {
          navigateTo('/dashboard')
        }
        refreshSosAndVolunteers()
      })
      .catch(() => {
        if (!active) return
        setAuthToken(null)
        setAuthTokenState(null)
        setAuthUser(null)
        setAuthChecking(false)
        window.localStorage.removeItem('byteforge_auth_token')
        window.sessionStorage.removeItem('byteforge_auth_token')
        navigateTo('/login')
      })
    return () => {
      active = false
    }
  }, [authTokenState, navigateTo, refreshSosAndVolunteers, routePath])

  useEffect(() => {
    if (!authTokenState) return undefined
    const wsUrl = getWebSocketUrl(authTokenState)
    if (!wsUrl) return undefined

    let ws = null
    let heartbeatTimer = null
    let reconnectTimer = null
    let closedByCleanup = false

    const connect = () => {
      if (closedByCleanup) return
      setWsStatus('connecting')
      try {
        ws = new WebSocket(wsUrl)
      } catch {
        setWsStatus('disconnected')
        return
      }

      ws.onopen = () => {
        setWsStatus('connected')
        heartbeatTimer = window.setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send('ping')
          }
        }, 25000)
      }

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data)
          if (payload?.event_id) {
            if (seenEventIdsRef.current.has(payload.event_id)) return
            seenEventIdsRef.current.add(payload.event_id)
          }
          const eventType = payload?.event_type || ''
          if (eventType.startsWith('hazard.') || eventType.startsWith('shelter.')) {
            checkHealthAndRecover()
          } else if (eventType.startsWith('sos.') || eventType.startsWith('volunteer.')) {
            refreshSosAndVolunteers()
          }
        } catch {
          // Ignore malformed frames
        }
      }

      ws.onclose = () => {
        setWsStatus('disconnected')
        if (heartbeatTimer) window.clearInterval(heartbeatTimer)
        if (!closedByCleanup) {
          reconnectTimer = window.setTimeout(connect, 4000)
        }
      }
    }

    connect()
    return () => {
      closedByCleanup = true
      if (heartbeatTimer) window.clearInterval(heartbeatTimer)
      if (reconnectTimer) window.clearTimeout(reconnectTimer)
      if (ws) ws.close()
      setWsStatus('disconnected')
    }
  }, [authTokenState, checkHealthAndRecover, refreshSosAndVolunteers])

  const handleAuthenticated = (authResponse, rememberMe) => {
    const token = authResponse?.access_token
    if (!token) return
    setAuthToken(token)
    setAuthTokenState(token)
    setAuthUser(authResponse.user || null)
    setAuthChecking(false)
    if (rememberMe) {
      window.localStorage.setItem('byteforge_auth_token', token)
      window.sessionStorage.removeItem('byteforge_auth_token')
    } else {
      window.sessionStorage.setItem('byteforge_auth_token', token)
      window.localStorage.removeItem('byteforge_auth_token')
    }
    navigateTo('/dashboard')
  }

  const handleLogout = async () => {
    try {
      await logoutUser()
    } catch {
      // Proceed with local sign-out even if offline
    }
    setAuthToken(null)
    setAuthTokenState(null)
    setAuthUser(null)
    setAuthChecking(false)
    setSosRequests([])
    setVolunteers([])
    window.localStorage.removeItem('byteforge_auth_token')
    window.sessionStorage.removeItem('byteforge_auth_token')
    navigateTo('/login')
  }

  if (authChecking) {
    return (
      <div className="auth-loading-screen" role="status" aria-live="polite">
        <div className="brand-badge">BYTEFORGE</div>
        <p>Verifying secure session...</p>
      </div>
    )
  }

  if (!authUser) {
    return (
      <AuthPanel
        initialMode={routePath === '/register' ? 'register' : 'login'}
        onModeChange={(nextMode) => {
          if (nextMode === 'register') navigateTo('/register')
          else if (nextMode === 'login') navigateTo('/login')
        }}
        onAuthenticated={handleAuthenticated}
      />
    )
  }

  return (
    <div className="app-frame">
      <header className="topbar">
        <div className="topbar-brand">
          <span className="brand-badge">BYTEFORGE</span>
          <div className="brand-titles">
            <h1>Disaster Relief Shelter Coordination &amp; Flood-Safe Route Navigator</h1>
          </div>
        </div>

        <nav className="topbar-nav" aria-label="Workspace views">
          <button
            type="button"
            className={`nav-view-btn ${activeView === 'map' ? 'nav-view-btn--active' : ''}`}
            onClick={() => setActiveView('map')}
          >
            Operations Map
          </button>
          <button
            type="button"
            className={`nav-view-btn ${activeView === 'shelters' ? 'nav-view-btn--active' : ''}`}
            onClick={() => {
              setIsPickingLocation(false)
              setIsPickingRouteStart(false)
              setActiveView('shelters')
            }}
          >
            Shelters
          </button>
          <button
            type="button"
            className={`nav-view-btn ${activeView === 'hazards' ? 'nav-view-btn--active' : ''}`}
            onClick={() => {
              setIsPickingLocation(false)
              setIsPickingRouteStart(false)
              setActiveView('hazards')
            }}
          >
            Hazard Management
          </button>
          <button
            type="button"
            className={`nav-view-btn ${activeView === 'offline' ? 'nav-view-btn--active' : ''}`}
            onClick={() => {
              setIsPickingLocation(false)
              setIsPickingRouteStart(false)
              setActiveView('offline')
            }}
          >
            Offline &amp; Sync
          </button>
          <button
            type="button"
            className={`nav-view-btn ${activeView === 'ops' ? 'nav-view-btn--active' : ''}`}
            onClick={() => {
              setIsPickingLocation(false)
              setIsPickingRouteStart(false)
              setActiveView('ops')
              refreshOperationsOverview()
            }}
          >
            Overview
          </button>
          <button
            type="button"
            className={`nav-view-btn ${activeView === 'sos' ? 'nav-view-btn--active' : ''}`}
            onClick={() => {
              setIsPickingLocation(false)
              setIsPickingRouteStart(false)
              setActiveView('sos')
              refreshSosAndVolunteers()
            }}
          >
            SOS &amp; Dispatch
          </button>
        </nav>

        <div className="topbar-auth-group">
          <div className="user-pill">
            <span className="ws-dot" data-status={wsStatus} title={`WebSocket: ${wsStatus}`} />
            <span>
              {authUser.full_name} ({authUser.role.replace('_', ' ')})
            </span>
            <button type="button" className="nav-view-btn" onClick={handleLogout}>
              Logout
            </button>
          </div>
        </div>

        <BackendStatusBadge
          browserOnline={browserOnline}
          healthState={healthState}
          pendingQueueCount={pendingQueueCount}
          isSyncing={isSyncing}
          onRecheck={checkHealthAndRecover}
          onOpenOfflinePanel={() => setActiveView('offline')}
        />
      </header>

      {activeView === 'map' && (
        <main className="workspace-layout">
          <DashboardSidebar
            isOnline={isOnline}
            isUsingCachedData={isUsingCachedData}
            lastCachedAt={cacheTimestamps.latestCachedAt}
            pendingQueueCount={pendingQueueCount}
            shelters={allShelters}
            sheltersLoading={sheltersLoading}
            sheltersError={sheltersError}
            hazards={allHazards}
            hazardsLoading={hazardsLoading}
            hazardsError={hazardsError}
            contacts={contacts}
            visibleLayers={visibleLayers}
            onToggleLayer={handleToggleLayer}
            selectedItem={selectedItem}
            onSelectItem={setSelectedItem}
            onResetView={handleResetView}
            onOpenShelterManager={() => setActiveView('shelters')}
            onOpenHazardConsole={() => setActiveView('hazards')}
            onOpenOfflinePanel={() => setActiveView('offline')}
            onStartReportHazard={handleOpenReportModal}
            routeForm={routeForm}
            onChangeRouteForm={setRouteForm}
            isPickingRouteStart={isPickingRouteStart}
            onStartPickRouteStart={handleStartPickRouteStart}
            onCancelPickRouteStart={() => setIsPickingRouteStart(false)}
            onCalculateRoute={() => runRouteCalculation('')}
            onRecalculateRoute={() => runRouteCalculation('Route recalculated on demand.')}
            onCompareAlgorithms={handleCompareAlgorithms}
            onClearRoute={() => {
              setActiveRoute(null)
              setRouteComparison(null)
              setRouteError('')
              setRouteNotice('')
            }}
            isCalculatingRoute={isCalculatingRoute}
            activeRoute={activeRoute}
            routeComparison={routeComparison}
            routeVisible={routeVisible}
            onToggleRouteVisible={() => setRouteVisible((prev) => !prev)}
            routeError={routeError}
            routeNotice={routeNotice}
          />
          <DisasterMap
            shelters={allShelters}
            hazards={allHazards}
            roadSegments={roadNetwork.segments}
            activeRoute={activeRoute}
            routeVisible={routeVisible}
            routeStartPreview={routeStartPreview}
            visibleLayers={visibleLayers}
            selectedItem={selectedItem}
            onSelectItem={setSelectedItem}
            resetNonce={resetNonce}
            onResetView={handleResetView}
            isPickingLocation={isPickingLocation}
            isPickingRouteStart={isPickingRouteStart}
            pickedLocation={pickedLocation}
            onMapLocationPicked={handleMapLocationPicked}
            onRouteStartPicked={handleRouteStartPicked}
            onCancelPickingLocation={handleCancelPickingLocation}
            onCancelPickRouteStart={() => setIsPickingRouteStart(false)}
          />
        </main>
      )}

      {activeView === 'shelters' && (
        <main className="manager-workspace">
          <ShelterManagementPanel
            shelters={displayedShelters}
            isOnline={isOnline}
            loading={managerLoading && isOnline}
            error={managerError}
            statusFilter={statusFilter}
            searchQuery={searchQuery}
            onStatusFilterChange={setStatusFilter}
            onSearchQueryChange={setSearchQuery}
            onRefresh={handleManualShelterRefresh}
            onCreateShelter={handleCreateShelter}
            onUpdateShelter={handleUpdateShelter}
            onDeleteShelter={handleDeleteShelter}
            onViewOnMap={handleViewShelterOnMap}
          />
        </main>
      )}

      {activeView === 'hazards' && (
        <main className="manager-workspace">
          <HazardManagementPanel
            allHazards={allHazards}
            hazards={displayedHazards}
            roadSegments={roadNetwork.segments}
            isOnline={isOnline}
            loading={hazardManagerLoading && isOnline}
            error={hazardManagerError}
            statusFilter={hazardStatusFilter}
            severityFilter={hazardSeverityFilter}
            typeFilter={hazardTypeFilter}
            onStatusFilterChange={setHazardStatusFilter}
            onSeverityFilterChange={setHazardSeverityFilter}
            onTypeFilterChange={setHazardTypeFilter}
            onRefresh={handleManualHazardRefresh}
            onOpenReportModal={handleOpenReportModal}
            onVerifyHazard={handleVerifyHazard}
            onRejectHazard={handleRejectHazard}
            onClearHazard={handleClearHazard}
            onViewOnMap={handleViewHazardOnMap}
            feedbackNotice={hazardFeedback}
            onDismissFeedback={() => setHazardFeedback('')}
          />
        </main>
      )}

      {activeView === 'offline' && (
        <main className="manager-workspace">
          <OfflineSyncPanel
            isOnline={isOnline}
            browserOnline={browserOnline}
            isUsingCachedData={isUsingCachedData}
            cacheTimestamps={cacheTimestamps}
            sheltersCount={allShelters.length}
            shelterResourcesCount={allShelters.filter((s) => Boolean(s.resources)).length}
            hazardsCount={allHazards.length}
            roadSegmentsCount={roadNetwork.segments?.length || 0}
            contacts={contacts}
            contactsLoading={contactsLoading}
            contactsError={contactsError}
            queuedReports={queuedReports}
            queueLoading={queueLoading}
            isSyncing={isSyncing}
            syncNotice={syncNotice}
            syncError={syncError}
            onSyncNow={runQueueSynchronization}
            onRetryItem={runQueueSynchronization}
            onRemoveQueueItem={async (localId) => {
              await removeQueuedHazardReport(localId)
              await refreshQueueFromDb()
            }}
            onClearSynchronized={async () => {
              await clearSynchronizedHazardReports()
              await refreshQueueFromDb()
            }}
            onOpenReportModal={handleOpenReportModal}
            onRefreshAll={checkHealthAndRecover}
          />
        </main>
      )}

      {activeView === 'ops' && (
        <main className="manager-workspace">
          <OperationsDashboardPanel
            stats={dashboardStats}
            alerts={alerts}
            isOnline={isOnline}
            loading={opsLoading}
            error={opsError}
            onRefresh={refreshOperationsOverview}
            onCreateAlert={async (payload) => {
              await createAlert(payload)
              await refreshOperationsOverview()
            }}
            onAcknowledgeAlert={async (id) => {
              await acknowledgeAlert(id)
              await refreshOperationsOverview()
            }}
            onResolveAlert={async (id) => {
              await resolveAlert(id)
              await refreshOperationsOverview()
            }}
          />
        </main>
      )}

      {activeView === 'sos' && (
        <main className="manager-workspace">
          <SosVolunteerPanel
            user={authUser}
            sosRequests={sosRequests}
            volunteers={volunteers}
            onRefresh={refreshSosAndVolunteers}
            isOffline={!isOnline}
          />
        </main>
      )}

      {reportModalOpen && (
        <HazardReportModal
          draftForm={draftHazardForm}
          onChangeDraftForm={setDraftHazardForm}
          roadSegments={roadNetwork.segments}
          isOnline={isOnline}
          isSaving={reportSubmitting}
          onStartPickOnMap={handleStartPickOnMap}
          onClose={() => {
            if (!reportSubmitting) setReportModalOpen(false)
          }}
          onSubmit={handleSubmitHazardReport}
        />
      )}
    </div>
  )
}

export default App
