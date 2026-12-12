import { useCallback, useEffect, useState } from 'react'
import { fetchHealthStatus } from './api/client'
import './App.css'

function App() {
  const [healthState, setHealthState] = useState({
    status: 'loading',
    data: null,
    error: null,
  })

  const handleRecheck = useCallback(async () => {
    setHealthState({ status: 'loading', data: null, error: null })
    try {
      const data = await fetchHealthStatus()
      setHealthState({ status: 'connected', data, error: null })
    } catch (err) {
      setHealthState({
        status: 'error',
        data: null,
        error: err instanceof Error ? err.message : 'Unable to reach backend API',
      })
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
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
      })
    return () => controller.abort()
  }, [])

  return (
    <main className="app-shell">
      <header className="app-header">
        <span className="eyebrow">BYTEFORGE</span>
        <h1>Disaster Relief Shelter Coordination &amp; Flood-Safe Route Navigator</h1>
        <p className="subtitle">
          Base project workspace initialized. Map visualization and Dijkstra / A* routing modules
          will be integrated in upcoming milestones.
        </p>
      </header>

      <section className="status-card" aria-live="polite">
        <div className="status-card-header">
          <h2>Backend Integration Status</h2>
          <button
            type="button"
            className="recheck-button"
            onClick={handleRecheck}
            disabled={healthState.status === 'loading'}
          >
            {healthState.status === 'loading' ? 'Checking...' : 'Recheck /api/health'}
          </button>
        </div>

        {healthState.status === 'loading' && (
          <p className="status-message">Querying FastAPI health endpoint...</p>
        )}

        {healthState.status === 'connected' && healthState.data && (
          <dl className="status-details">
            <div>
              <dt>API Status</dt>
              <dd>{healthState.data.status}</dd>
            </div>
            <div>
              <dt>Service</dt>
              <dd>{healthState.data.service}</dd>
            </div>
            <div>
              <dt>Environment</dt>
              <dd>{healthState.data.environment}</dd>
            </div>
            <div>
              <dt>Database (SQLite)</dt>
              <dd>{healthState.data.database}</dd>
            </div>
          </dl>
        )}

        {healthState.status === 'error' && (
          <div className="status-error">
            <p>
              <strong>Backend unreachable:</strong> {healthState.error}
            </p>
            <p className="hint">
              Start the FastAPI server from <code>backend/</code> with{' '}
              <code>uvicorn app.main:app --reload</code>.
            </p>
          </div>
        )}
      </section>
    </main>
  )
}

export default App
