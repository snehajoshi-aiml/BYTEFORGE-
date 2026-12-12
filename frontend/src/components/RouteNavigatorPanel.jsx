function RouteNavigatorPanel({
  routeForm,
  onChangeRouteForm,
  isPickingRouteStart,
  onStartPickRouteStart,
  onCancelPickRouteStart,
  onCalculateRoute,
  onRecalculateRoute,
  onClearRoute,
  isCalculating,
  activeRoute,
  routeError,
  routeNotice,
  onSelectShelter,
}) {
  const handleFieldChange = (field) => (event) => {
    onChangeRouteForm((prev) => ({
      ...prev,
      [field]: event.target.value,
    }))
  }

  return (
    <section className="panel-section route-panel" aria-label="Flood-safe route navigator">
      <div className="section-heading-row">
        <h2>Route Navigator</h2>
        <span className="section-caption">Dijkstra &amp; A* (Demo)</span>
      </div>

      <p className="route-disclaimer">
        Uses synthetic demo road network &amp; verified hazards only (not real-world GPS traffic).
      </p>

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
            <button
              type="button"
              className="btn-secondary btn-sm"
              onClick={onStartPickRouteStart}
            >
              Select Start on Map
            </button>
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
            <option value="walking">Walking</option>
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

        {activeRoute && (
          <>
            <button
              type="button"
              className="btn-secondary btn-sm"
              onClick={onRecalculateRoute}
              disabled={isCalculating}
            >
              Recalculate Route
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
