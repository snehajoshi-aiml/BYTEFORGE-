const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

/**
 * Fetch live API and SQLite connectivity status from the FastAPI backend.
 */
export async function fetchHealthStatus(signal) {
  const response = await fetch(`${API_BASE_URL}/api/health`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  })

  let body = null
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    body = await response.json()
  }

  if (!response.ok) {
    const detail = body?.detail || `HTTP ${response.status} ${response.statusText}`
    throw new Error(detail)
  }

  return body
}
