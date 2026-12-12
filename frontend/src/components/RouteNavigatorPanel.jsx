import { useState } from 'react'

function RouteNavigatorPanel({
  routeForm,
  onChangeRouteForm,
  isPickingRouteStart,
  onStartPickRouteStart,
  onCancelPickRouteStart,
  onCalculateRoute,
  onRecalculateRoute,
  onCompareAlgorithms,
  onClearRoute,
  isCalculating,
  activeRoute,
  routeComparison,
  routeVisible = true,
  onToggleRouteVisible,
  routeError,
  routeNotice,
  onSelectShelter,
}) {
  const [geoError, setGeoError] = useState('')
  const [geoStatus, setGeoStatus] = useState('idle')
  const [locating, setLocating] = useState(false)

  const parsedLat = Number(routeForm.startLatitude)
  const parsedLon = Number(routeForm.startLongitude)
  const coordsValid =
    Number.isFinite(parsedLat) &&
    Number.isFinite(parsedLon) &&
    parsedLat >= -90 &&
    parsedLat <= 90 &&
    parsedLon >= -180 &&
    parsedLon <= 180
  const inNetworkCoverage =
    coordsValid &&
    parsedLat >= 15.32 &&
    parsedLat <= 15.41 &&
    parsedLon >= 75.08 &&
    parsedLon <= 75.17

  const handleUseDemoLocation = () => {
    setGeoError('')
    onChangeRouteForm((prev) => ({
      ...prev,
      startLatitude: '15.3647',
      startLongitude: '75.1240',
    }))
  }

  const handleFieldChange = (field) => (event) => {
    onChangeRouteForm((prev) => ({
      ...prev,
      [field]: event.target.value,
    }))
  }

  const handleUseCurrentLocation = () => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setGeoError('Browser geolocation is not supported here.')
      return
    }
    setGeoError('')
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        onChangeRouteForm((prev) => ({
          ...prev,
          startLatitude: pos.coords.latitude.toFixed(4),
          startLongitude: pos.coords.longitude.toFixed(4),
        }))
        setGeoStatus('granted')
        setLocating(false)
      },
      (err) => {
        setLocating(false)
        if (err?.code === 1) {
          setGeoStatus('denied')
          setGeoError('Location permission denied. Select a point on the map or use the Hubballi demo location.')
        } else if (err?.code === 3) {
          setGeoStatus('timeout')
          setGeoError('Location request timed out. Please try again or select a point on the map.')
        } else {
          setGeoStatus('unavailable')
          setGeoError('Location unavailable on this device. Select a point on the map or use the Hubballi demo location.')
        }
      },
      { enableHighAccuracy: true, timeout: 8000 }
    )
  }

  return (
    <section className="panel-section route-panel" aria-label="Flood-safe route navigator">
      <div className="section-heading-row">
        <h2>Route Navigator</h2>
        <span className="section-caption">Dijkstra &amp; A* (Hubballi Demo)</span>
      </div>

      <p className="route-disclaimer">
        Uses synthetic Hubballi road network &amp; verified hazards only (not real-world GPS traffic).
      </p>

      <div className="route-status-strip">
        <span className={`badge ${inNetworkCoverage ? 'status-online-pill' : 'urgency-medium'}`}>
          {!coordsValid
            ? 'Invalid Coordinates'
            : inNetworkCoverage
              ? 'Within Hubballi Network Coverage'
              : 'Outside Network Coverage'}
        </span>
        {geoStatus !== 'idle' && (
          <span className="badge">Location: {geoStatus}</span>
        )}
        <button type="button" className="btn-secondary btn-sm" onClick={handleUseDemoLocation}>
          Use Demo Location
        </button>
      </div>

      <div className="route-form-grid">
        <label className="route-field">
          <span>Start Lat</span>
          <input
            type="number"
            step="0.0001"
            value={routeForm.startLatitude}
            onChange={handleFieldChange('startLatitude')}
          />
        </label>

        <label className="route-field">
          <span>Start Lng</span>
          <input
            type="number"
            step="0.0001"
            value={routeForm.startLongitude}
            onChange={handleFieldChange('startLongitude')}
          />
        </label>

        <div className="route-pick-row route-field--full">
          {isPickingRouteStart ? (
            <button
              type="button"
              className="btn-secondary btn-sm route-pick-btn--active"
              onClick={onCancelPickRouteStart}
            >
              Click Map to Set Start (Cancel)
            </button>
          ) : (
            <div className="card-actions" style={{ width: '100%' }}>
              <button
                type="button"
                className="btn-secondary btn-sm"
                onClick={onStartPickRouteStart}
                style={{ flex: 1 }}
              >
                Select Start on Map
              </button>
              <button
                type="button"
                className="btn-secondary btn-sm"
                onClick={handleUseCurrentLocation}
                disabled={locating}
              >
                {locating ? 'Locating...' : 'My Location'}
              </button>
            </div>
          )}
        </div>

        <label className="route-field">
          <span>Required Beds</span>
          <input
            type="number"
            min="1"
            step="1"
            value={routeForm.requiredBeds}
            onChange={handleFieldChange('requiredBeds')}
            placeholder="1"
          />
        </label>

        <label className="route-field">
          <span>Travel Mode</span>
          <select value={routeForm.travelMode} onChange={handleFieldChange('travelMode')}>
            <option value="vehicle">Vehicle</option>
            <option value="walking">Pedestrian</option>
          </select>
        </label>

        <label className="route-field route-field--full">
          <span>Algorithm</span>
          <select value={routeForm.algorithm} onChange={handleFieldChange('algorithm')}>
            <option value="astar">A* (Admissible Euclidean)</option>
            <option value="dijkstra">Dijkstra (Shortest Cost)</option>
          </select>
        </label>
      </div>

      <div className="route-actions">
        <button
          type="button"
          className="btn-primary btn-sm"
          onClick={onCalculateRoute}
          disabled={isCalculating}
        >
          {isCalculating ? 'Calculating...' : 'Calculate Safe Route'}
        </button>

        <button
          type="button"
          className="btn-secondary btn-sm"
          onClick={onCompareAlgorithms}
          disabled={isCalculating}
        >
          Compare Dijkstra vs A*
        </button>

        {activeRoute && (
          <>
            <button
              type="button"
              className="btn-secondary btn-sm"
              onClick={onRecalculateRoute}
              disabled={isCalculating}
            >
              Recalculate
            </button>
            <button
              type="button"
              className="btn-secondary btn-sm"
              onClick={onToggleRouteVisible}
            >
              {routeVisible ? 'Hide Route' : 'Show Route'}
            </button>
            <button
              type="button"
              className="btn-secondary btn-sm"
              onClick={onClearRoute}
              disabled={isCalculating}
            >
              Clear
            </button>
          </>
        )}
      </div>

      {geoError && (
        <div className="form-error-banner" role="alert">
          {geoError}
        </div>
      )}

      {routeNotice && (
        <div className="route-notice-banner" role="status">
          {routeNotice}
        </div>
      )}

      {routeError && (
        <div className="form-error-banner" role="alert">
          {routeError}
        </div>
      )}

      {routeComparison && (
        <div className="route-result-card" aria-label="Algorithm comparison">
          <div className="route-result-header">
            <span className="route-algo-pill">Dijkstra vs A* Comparison</span>
            <span className="route-recalc-pill">
              {routeComparison.costs_match ? 'Optimal Costs Match' : 'Cost Delta'}
            </span>
          </div>
          <div className="route-metrics-grid">
            <div>
              <span>Dijkstra Nodes</span>
              <strong>{routeComparison.dijkstra_visited_nodes}</strong>
            </div>
            <div>
              <span>A* Nodes</span>
              <strong>{routeComparison.astar_visited_nodes}</strong>
            </div>
            <div>
              <span>Avoided Blocks</span>
              <strong>{routeComparison.astar.blocked_segment_ids.length}</strong>
            </div>
          </div>
        </div>
      )}

      {activeRoute && (
        <div className="route-result-card">
          <div className="route-result-header">
            <span className="route-algo-pill">
              {activeRoute.algorithm === 'astar' ? 'A*' : 'Dijkstra'} ·{' '}
              {activeRoute.travel_mode.toUpperCase()}
            </span>
            {activeRoute.recalculated_from_hazard_change && (
              <span className="route-recalc-pill">Auto-Recalculated</span>
            )}
          </div>

          <button
            type="button"
            className="route-shelter-link"
            onClick={() =>
              onSelectShelter({ kind: 'shelter', ...activeRoute.selected_shelter })
            }
          >
            {activeRoute.selected_shelter.name}
          </button>

          <div className="route-metrics-grid">
            <div>
              <span>Available Beds</span>
              <strong>
                {activeRoute.selected_shelter.available_beds} /{' '}
                {activeRoute.selected_shelter.total_beds}
              </strong>
            </div>
            <div>
              <span>Distance</span>
              <strong>{activeRoute.distance_km.toFixed(2)} km</strong>
            </div>
            <div>
              <span>Travel Cost</span>
              <strong>
                {activeRoute.estimated_travel_cost.toFixed(1)} {activeRoute.cost_unit}
              </strong>
            </div>
          </div>

          {activeRoute.segments.length > 0 && (
            <div className="route-segments-list">
              <span>Road Path ({activeRoute.segments.length} segments):</span>
              <ol>
                {activeRoute.segments.map((seg) => (
                  <li key={`${seg.segment_id}-${seg.source_node}-${seg.target_node}`}>
                    <strong>{seg.segment_id}</strong> {seg.name} ({seg.distance_km.toFixed(2)} km)
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
      )}
    </section>
  )
}

export default RouteNavigatorPanel
