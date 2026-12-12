import { useCallback, useEffect, useState } from 'react'
import { fetchLiveSituation } from '../api/client'

export default function LiveSituationPanel({ isOnline }) {
  const [situation, setSituation] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const loadSituation = useCallback(async (forceRefresh = false) => {
    setLoading(true)
    setError('')
    try {
      const data = await fetchLiveSituation({ forceRefresh })
      setSituation(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load live situation.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!isOnline) return undefined
    let active = true
    fetchLiveSituation({ forceRefresh: false })
      .then((data) => {
        if (active) setSituation(data)
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load live situation.')
        }
      })
    return () => {
      active = false
    }
  }, [isOnline])

  const weather = situation?.weather
  const imd = situation?.official_warnings
  const sachet = situation?.national_alerts

  return (
    <section className="panel-card" aria-label="Live external weather and official alert status">
      <div className="panel-header">
        <div>
          <h3>Live Situation &amp; External Weather</h3>
          <p className="manager-subtitle">
            External weather from Open-Meteo; official IMD and NDMA SACHET feeds report honest
            availability status.
          </p>
        </div>
        <button
          type="button"
          className="btn-secondary"
          onClick={() => loadSituation(true)}
          disabled={loading || !isOnline}
        >
          {loading ? 'Refreshing...' : 'Refresh Live Weather'}
        </button>
      </div>

      {error && <div className="auth-alert error">{error}</div>}

      <div className="form-grid-2">
        <div className="entity-item">
          <div className="entity-item-top">
            <strong>Hubballi Weather ({weather?.source || 'Open-Meteo'})</strong>
            <span className="badge">
              {weather?.is_stale
                ? 'Cached (Stale)'
                : weather?.status === 'ok'
                  ? 'Live External'
                  : weather?.status || 'Unavailable'}
            </span>
          </div>
          {weather?.status === 'ok' || weather?.status === 'stale' ? (
            <>
              <p>
                <strong>{weather.condition}</strong> · {weather.temperature_c}°C · Humidity{' '}
                {weather.relative_humidity_pct}%
              </p>
              <p>
                Rainfall: {weather.rain_mm ?? 0} mm · Precipitation: {weather.precipitation_mm ?? 0}{' '}
                mm · Wind: {weather.wind_speed_kmh} km/h
              </p>
              <p className="manager-subtitle">
                Updated: {weather.fetched_at ? new Date(weather.fetched_at).toLocaleTimeString() : '—'}
              </p>
              {weather.error && <p className="auth-alert error">{weather.error}</p>}
            </>
          ) : (
            <p className="empty-state">
              {weather?.error || 'Live weather unavailable while offline.'}
            </p>
          )}
        </div>

        <div className="entity-item">
          <div className="entity-item-top">
            <strong>Official Warnings &amp; National Alerts</strong>
            <span className="badge">External Portals</span>
          </div>
          <p>
            <strong>{imd?.source || 'IMD'}:</strong> {imd?.message || 'Credentials required.'}{' '}
            {imd?.portal_url && (
              <a href={imd.portal_url} target="_blank" rel="noreferrer">
                IMD Portal
              </a>
            )}
          </p>
          <p>
            <strong>{sachet?.source || 'NDMA SACHET'}:</strong>{' '}
            {sachet?.message || 'Official portal link.'}{' '}
            {sachet?.portal_url && (
              <a href={sachet.portal_url} target="_blank" rel="noreferrer">
                SACHET Portal
              </a>
            )}
          </p>
        </div>
      </div>
    </section>
  )
}
