const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

let authToken = null

export function setAuthToken(token) {
  authToken = token || null
}

export function getAuthToken() {
  return authToken
}

export function getWebSocketUrl(token) {
  const activeToken = token || authToken
  if (!activeToken) return null
  if (API_BASE_URL) {
    const wsBase = API_BASE_URL.replace(/^http/, 'ws')
    return `${wsBase}/api/ws?token=${encodeURIComponent(activeToken)}`
  }
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${window.location.host}/api/ws?token=${encodeURIComponent(activeToken)}`
}

function formatApiErrorDetail(detail, fallbackMessage) {
  if (typeof detail === 'string' && detail.trim()) {
    return detail
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => {
        if (typeof item === 'string') return item
        const field = Array.isArray(item?.loc) ? item.loc[item.loc.length - 1] : null
        return field ? `${field}: ${item.msg}` : item?.msg
      })
      .filter(Boolean)
      .join('; ')
  }
  return fallbackMessage
}

async function requestJson(path, options = {}) {
  const { headers, ...restOptions } = options
  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...restOptions,
      headers: {
        Accept: 'application/json',
        ...(restOptions.body ? { 'Content-Type': 'application/json' } : {}),
        ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
        ...headers,
      },
    })
  } catch (err) {
    const networkError = new Error(
      err instanceof Error ? err.message : 'Network connection failed'
    )
    networkError.name = err?.name || 'NetworkError'
    networkError.isNetworkError = err?.name !== 'AbortError'
    throw networkError
  }

  let body = null
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    body = await response.json()
  }

  if (!response.ok) {
    const fallback = `HTTP ${response.status} ${response.statusText}`
    const apiError = new Error(formatApiErrorDetail(body?.detail, fallback))
    apiError.status = response.status
    apiError.isNetworkError = response.status >= 502
    throw apiError
  }

  return body
}

/**
 * Fetch live API and SQLite connectivity status from the FastAPI backend.
 */
export function fetchHealthStatus(signal) {
  return requestJson('/api/health', { method: 'GET', signal })
}

/**
 * List shelters from the FastAPI backend with optional status/search query filters.
 */
export function fetchShelters({ status, search } = {}, signal) {
  const params = new URLSearchParams()
  if (status && status !== 'all') {
    params.set('status', status)
  }
  if (search && search.trim()) {
    params.set('search', search.trim())
  }
  const query = params.toString()
  return requestJson(`/api/shelters${query ? `?${query}` : ''}`, {
    method: 'GET',
    signal,
  })
}

export function fetchShelterById(id, signal) {
  return requestJson(`/api/shelters/${id}`, { method: 'GET', signal })
}

export function createShelter(payload) {
  return requestJson('/api/shelters', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateShelter(id, payload) {
  return requestJson(`/api/shelters/${id}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export function deleteShelter(id) {
  return requestJson(`/api/shelters/${id}`, {
    method: 'DELETE',
  })
}

/**
 * List hazard reports from the FastAPI backend with optional filters.
 */
export function fetchHazards({ status, severity, hazardType } = {}, signal) {
  const params = new URLSearchParams()
  if (status && status !== 'all') {
    params.set('status', status)
  }
  if (severity && severity !== 'all') {
    params.set('severity', severity)
  }
  if (hazardType && hazardType !== 'all') {
    params.set('hazard_type', hazardType)
  }
  const query = params.toString()
  return requestJson(`/api/hazards${query ? `?${query}` : ''}`, {
    method: 'GET',
    signal,
  })
}

export function fetchHazardById(id, signal) {
  return requestJson(`/api/hazards/${id}`, { method: 'GET', signal })
}

export function createHazard(payload) {
  return requestJson('/api/hazards', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function verifyHazard(id, payload = {}) {
  return requestJson(`/api/hazards/${id}/verify`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function rejectHazard(id, payload = {}) {
  return requestJson(`/api/hazards/${id}/reject`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function clearHazard(id, payload = {}) {
  return requestJson(`/api/hazards/${id}/clear`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

/**
 * Fetch the synthetic road network and live hazard-blocked segment states.
 */
export function fetchRoadNetwork(signal) {
  return requestJson('/api/routes/network', { method: 'GET', signal })
}

/**
 * Calculate a flood-safe route to the best eligible open shelter.
 */
export function calculateSafeRoute(payload) {
  return requestJson('/api/routes/calculate', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

/**
 * Retrieve a tracked route (reflecting backend automatic recalculation on hazard updates).
 */
export function fetchTrackedRoute(routeId, signal) {
  return requestJson(`/api/routes/${routeId}`, { method: 'GET', signal })
}

/**
 * Fetch emergency coordination contacts for online display and offline caching.
 */
export function fetchEmergencyContacts(signal) {
  return requestJson('/api/contacts', { method: 'GET', signal })
}

export function compareRoutingAlgorithms(payload) {
  return requestJson('/api/routes/compare', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchDashboardStats(signal) {
  return requestJson('/api/dashboard/stats', { method: 'GET', signal })
}

export function fetchAlerts({ status, severity, category } = {}, signal) {
  const params = new URLSearchParams()
  if (status && status !== 'all') params.set('status', status)
  if (severity && severity !== 'all') params.set('severity', severity)
  if (category && category !== 'all') params.set('category', category)
  const query = params.toString()
  return requestJson(`/api/alerts${query ? `?${query}` : ''}`, { method: 'GET', signal })
}

export function createAlert(payload) {
  return requestJson('/api/alerts', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function acknowledgeAlert(id) {
  return requestJson(`/api/alerts/${id}/acknowledge`, { method: 'POST' })
}

export function resolveAlert(id) {
  return requestJson(`/api/alerts/${id}/resolve`, { method: 'POST' })
}

// --- Authentication & RBAC ---

export function loginUser(payload) {
  return requestJson('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function registerUser(payload) {
  return requestJson('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchCurrentUser(signal) {
  return requestJson('/api/auth/me', { method: 'GET', signal })
}

export function logoutUser() {
  return requestJson('/api/auth/logout', { method: 'POST' })
}

export function forgotPassword(email) {
  return requestJson('/api/auth/forgot-password', {
    method: 'POST',
    body: JSON.stringify({ email }),
  })
}

// --- SOS Rescue & Volunteer Dispatch (Simulated) ---

export function fetchSosRequests(signal) {
  return requestJson('/api/sos', { method: 'GET', signal })
}

export function createSosRequest(payload) {
  return requestJson('/api/sos', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchVolunteers(signal) {
  return requestJson('/api/volunteers', { method: 'GET', signal })
}

export function assignVolunteer(volunteerId, sosId) {
  return requestJson(`/api/volunteers/${volunteerId}/assign`, {
    method: 'POST',
    body: JSON.stringify({ sos_id: sosId }),
  })
}

export function updateVolunteerTaskStatus(volunteerId, status) {
  return requestJson(`/api/volunteers/${volunteerId}/task-status`, {
    method: 'POST',
    body: JSON.stringify({ status }),
  })
}


// --- Live External Weather & Official Alert Status ---

export function fetchLiveSituation({ lat = 15.3647, lon = 75.124, forceRefresh = false } = {}, signal) {
  const params = new URLSearchParams({
    lat: String(lat),
    lon: String(lon),
    force_refresh: String(Boolean(forceRefresh)),
  })
  return requestJson(`/api/live/situation?${params.toString()}`, { method: 'GET', signal })
}
