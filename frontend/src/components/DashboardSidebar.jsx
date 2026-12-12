import { useState } from 'react'
import { DEMO_DATA_DISCLAIMER } from '../data/demoOperationsData'
import {
  HAZARD_SEVERITY_STYLES,
  HAZARD_STATUS_META,
  HAZARD_TYPE_META,
  SHELTER_STYLES,
  getShelterVisualKey,
} from '../utils/mapIcons'
import MapLegend from './MapLegend'
import MarkerGlyph from './MarkerGlyph'
import RouteNavigatorPanel from './RouteNavigatorPanel'

function formatCachedTime(isoString) {
  if (!isoString) return 'unknown time'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleTimeString()
}

function DashboardSidebar({
  isOnline,
  isUsingCachedData,
  lastCachedAt,
  pendingQueueCount,
  shelters,
  sheltersLoading,
  sheltersError,
  hazards,
  hazardsLoading,
  hazardsError,
  contacts = [],
  visibleLayers,
  onToggleLayer,
  selectedItem,
  onSelectItem,
  onResetView,
  onOpenShelterManager,
  onOpenHazardConsole,
  onOpenOfflinePanel,
  onStartReportHazard,
  routeForm,
  onChangeRouteForm,
  isPickingRouteStart,
  onStartPickRouteStart,
  onCancelPickRouteStart,
  onCalculateRoute,
  onRecalculateRoute,
  onClearRoute,
  isCalculatingRoute,
  activeRoute,
  routeComparison,
  routeVisible,
  onToggleRouteVisible,
  onCompareAlgorithms,
  routeError,
  routeNotice,
}) {
  const [activeTab, setActiveTab] = useState('shelters')
  const [directorySearch, setDirectorySearch] = useState('')
  const [mapSeverityFilter, setMapSeverityFilter] = useState('all')

  const totalShelters = shelters.length
  const totalAvailableBeds = shelters.reduce((sum, s) => sum + s.available_beds, 0)
  const totalBedCapacity = shelters.reduce((sum, s) => sum + s.total_beds, 0)
  const openSheltersCount = shelters.filter((s) => s.operational_status === 'open').length

  const verifiedHazardsCount = hazards.filter((h) => h.status === 'verified').length
  const pendingHazardsCount = hazards.filter((h) => h.status === 'pending').length
  const clearedHazardsCount = hazards.filter((h) => h.status === 'cleared').length
  const rejectedHazardsCount = hazards.filter((h) => h.status === 'rejected').length

  const layerOptions = [
    { key: 'shelters', label: 'Shelters', icon: 'shelter', color: '#059669' },
    { key: 'flooded_road', label: 'Flooded Roads', icon: 'flooded_road', color: '#dc2626' },
    { key: 'waterlogged_street', label: 'Waterlogged', icon: 'waterlogged_street', color: '#d97706' },
    { key: 'blocked_bridge', label: 'Blocked Bridges', icon: 'blocked_bridge', color: '#b91c1c' },
    { key: 'power_line', label: 'Power Lines', icon: 'power_line', color: '#b45309' },
    { key: 'damaged_road', label: 'Damaged Roads', icon: 'damaged_road', color: '#991b1b' },
    { key: 'other_obstruction', label: 'Obstructions', icon: 'other_obstruction', color: '#ca8a04' },
  ]

  const searchNeedle = directorySearch.trim().toLowerCase()
  const visibleDirectoryShelters = shelters.filter((s) => {
    if (!searchNeedle) return true
    return (
      s.name.toLowerCase().includes(searchNeedle) ||
      (s.sector || '').toLowerCase().includes(searchNeedle)
    )
  })
  const visibleDirectoryHazards = hazards.filter((h) => {
    if (mapSeverityFilter !== 'all' && h.severity !== mapSeverityFilter) return false
    if (!searchNeedle) return true
    return (
      h.title.toLowerCase().includes(searchNeedle) ||
      h.description.toLowerCase().includes(searchNeedle)
    )
  })

  return (
    <aside className="dashboard-sidebar" aria-label="Operations summary and controls">
      <div className="demo-banner" role="note">
        <span className="demo-badge">DEMO DATA</span>
        <p>{DEMO_DATA_DISCLAIMER}</p>
      </div>

      {!isOnline && (
        <div className="offline-warning-banner" role="alert">
          <strong>Offline Mode:</strong> Showing cached data from{' '}
          {formatCachedTime(lastCachedAt)} (may be outdated). Server verification is unavailable.
          {pendingQueueCount > 0 && ` ${pendingQueueCount} report(s) queued for sync.`}
        </div>
      )}

      {isOnline && isUsingCachedData && (
        <div className="role-notice" role="status">
          Showing cached IndexedDB snapshot while refreshing from server...
        </div>
      )}

      {(sheltersError || hazardsError) && (
        <div className="sidebar-error-banner" role="alert">
          {sheltersError && (
            <div>
              <strong>Shelters notice:</strong> {sheltersError}
            </div>
          )}
          {hazardsError && (
            <div>
              <strong>Hazards notice:</strong> {hazardsError}
            </div>
          )}
        </div>
      )}

      <section className="panel-section" aria-label="Operational metrics">
        <div className="section-heading-row">
          <h2>Situation Overview</h2>
          <div className="inline-actions">
            <button type="button" className="text-action-btn" onClick={onStartReportHazard}>
              + Report Hazard
            </button>
            <button type="button" className="text-action-btn" onClick={onResetView}>
              Reset View
            </button>
          </div>
        </div>

        <div className="kpi-grid">
          <article className="kpi-card kpi-card--shelter">
            <span className="kpi-label">Total Shelters</span>
            <strong className="kpi-value">{sheltersLoading ? '—' : totalShelters}</strong>
            <span className="kpi-subtext">{openSheltersCount} currently open</span>
          </article>

          <article className="kpi-card kpi-card--beds">
            <span className="kpi-label">Available Beds</span>
            <strong className="kpi-value">{sheltersLoading ? '—' : totalAvailableBeds}</strong>
            <span className="kpi-subtext">of {totalBedCapacity} total beds</span>
          </article>

          <article className="kpi-card kpi-card--hazard">
            <span className="kpi-label">Active Hazards</span>
            <strong className="kpi-value">{hazardsLoading ? '—' : verifiedHazardsCount}</strong>
            <span className="kpi-subtext">{pendingHazardsCount} pending verification</span>
          </article>

          <article className="kpi-card kpi-card--verified">
            <span className="kpi-label">Verified Hazards</span>
            <strong className="kpi-value">{hazardsLoading ? '—' : verifiedHazardsCount}</strong>
            <span className="kpi-subtext">
              {clearedHazardsCount} cleared · {rejectedHazardsCount} rejected
            </span>
          </article>
        </div>
      </section>

      <RouteNavigatorPanel
        routeForm={routeForm}
        onChangeRouteForm={onChangeRouteForm}
        isPickingRouteStart={isPickingRouteStart}
        onStartPickRouteStart={onStartPickRouteStart}
        onCancelPickRouteStart={onCancelPickRouteStart}
        onCalculateRoute={onCalculateRoute}
        onRecalculateRoute={onRecalculateRoute}
        onCompareAlgorithms={onCompareAlgorithms}
        onClearRoute={onClearRoute}
        isCalculating={isCalculatingRoute}
        activeRoute={activeRoute}
        routeComparison={routeComparison}
        routeVisible={routeVisible}
        onToggleRouteVisible={onToggleRouteVisible}
        routeError={routeError}
        routeNotice={routeNotice}
        onSelectShelter={onSelectItem}
      />

      <section className="panel-section" aria-label="Map layer filters">
        <div className="section-heading-row">
          <h3>Map Layers</h3>
          <button
            type="button"
            className="text-action-btn"
            onClick={() => onToggleLayer('road_network')}
          >
            {visibleLayers.road_network ? 'Hide Demo Roads' : 'Show Demo Roads'}
          </button>
        </div>
        <div className="layer-toggles">
          {layerOptions.map((layer) => {
            const checked = visibleLayers[layer.key]
            return (
              <button
                key={layer.key}
                type="button"
                className={`layer-chip ${checked ? 'layer-chip--active' : ''}`}
                aria-pressed={checked}
                onClick={() => onToggleLayer(layer.key)}
              >
                <span className="layer-chip-icon" style={{ color: layer.color }}>
                  <MarkerGlyph kind={layer.icon} size={15} />
                </span>
                <span>{layer.label}</span>
              </button>
            )
          })}
        </div>
      </section>

      <section className="panel-section directory-section" aria-label="Shelter and hazard directory">
        <div className="section-heading-row">
          <h3>Directory</h3>
          <button
            type="button"
            className="text-action-btn"
            onClick={activeTab === 'shelters' ? onOpenShelterManager : onOpenHazardConsole}
          >
            {activeTab === 'shelters' ? 'Manage Shelters →' : 'Verify Hazards →'}
          </button>
        </div>

        <div className="directory-tabs" role="tablist" aria-label="Directory category">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'shelters'}
            className={`tab-btn ${activeTab === 'shelters' ? 'tab-btn--active' : ''}`}
            onClick={() => setActiveTab('shelters')}
          >
            Shelters ({visibleDirectoryShelters.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'hazards'}
            className={`tab-btn ${activeTab === 'hazards' ? 'tab-btn--active' : ''}`}
            onClick={() => setActiveTab('hazards')}
          >
            Hazards ({visibleDirectoryHazards.length})
          </button>
        </div>

        <div className="directory-filter-row">
          <input
            type="search"
            className="verification-notes-input"
            value={directorySearch}
            onChange={(e) => setDirectorySearch(e.target.value)}
            placeholder="Search shelter, sector, or hazard..."
            aria-label="Search shelters or hazards"
          />
          {activeTab === 'hazards' && (
            <select
              className="toolbar-select"
              value={mapSeverityFilter}
              onChange={(e) => setMapSeverityFilter(e.target.value)}
              aria-label="Filter hazards by severity"
            >
              <option value="all">All Severities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          )}
        </div>

        <ul className="directory-list">
          {activeTab === 'shelters'
            ? visibleDirectoryShelters.map((shelter) => {
                const visualKey = getShelterVisualKey(shelter)
                const style = SHELTER_STYLES[visualKey] || SHELTER_STYLES.open
                const isSelected =
                  selectedItem?.kind === 'shelter' && selectedItem?.id === shelter.id
                return (
                  <li key={shelter.id}>
                    <button
                      type="button"
                      className={`directory-item ${isSelected ? 'directory-item--selected' : ''}`}
                      onClick={() => onSelectItem({ kind: 'shelter', ...shelter })}
                    >
                      <span
                        className="directory-icon"
                        style={{ color: style.color, backgroundColor: style.ring }}
                      >
                        <MarkerGlyph kind="shelter" size={16} />
                      </span>
                      <span className="directory-main">
                        <strong>{shelter.name}</strong>
                        <span className="directory-meta">
                          {shelter.sector || 'Unspecified'} · {shelter.operational_status.toUpperCase()}
                        </span>
                      </span>
                      <span className="directory-right">
                        <span className="bed-pill" style={{ color: style.color }}>
                          {shelter.available_beds}/{shelter.total_beds} beds
                        </span>
                      </span>
                    </button>
                  </li>
                )
              })
            : visibleDirectoryHazards.map((hazard) => {
                const severity =
                  HAZARD_SEVERITY_STYLES[hazard.severity] || HAZARD_SEVERITY_STYLES.medium
                const typeMeta = HAZARD_TYPE_META[hazard.hazard_type] || {
                  label: hazard.hazard_type,
                }
                const statusMeta =
                  HAZARD_STATUS_META[hazard.status] || HAZARD_STATUS_META.pending
                const isSelected =
                  selectedItem?.kind === 'hazard' && selectedItem?.id === hazard.id
                return (
                  <li key={hazard.id}>
                    <button
                      type="button"
                      className={`directory-item ${isSelected ? 'directory-item--selected' : ''}`}
                      onClick={() => onSelectItem({ kind: 'hazard', ...hazard })}
                    >
                      <span
                        className="directory-icon"
                        style={{ color: severity.color, backgroundColor: severity.ring }}
                      >
                        <MarkerGlyph kind={hazard.hazard_type} size={16} />
                      </span>
                      <span className="directory-main">
                        <strong>{hazard.title}</strong>
                        <span className="directory-meta">
                          {typeMeta.label} · {statusMeta.label}
                        </span>
                      </span>
                      <span className="directory-right">
                        <span
                          className="severity-pill"
                          style={{ color: severity.color, backgroundColor: severity.ring }}
                        >
                          {hazard.severity.toUpperCase()}
                        </span>
                      </span>
                    </button>
                  </li>
                )
              })}
        </ul>
      </section>

      <section className="panel-section" aria-label="Cached emergency contacts">
        <div className="section-heading-row">
          <h3>Emergency Contacts</h3>
          <button type="button" className="text-action-btn" onClick={onOpenOfflinePanel}>
            Offline &amp; Sync →
          </button>
        </div>
        {contacts.length === 0 ? (
          <p className="route-disclaimer">No cached contacts yet.</p>
        ) : (
          <ul className="sidebar-contacts-list">
            {contacts.slice(0, 3).map((contact) => (
              <li key={contact.id}>
                <strong>{contact.agency_name}</strong>
                <span>
                  {contact.phone} · {contact.channel}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <MapLegend />
    </aside>
  )
}

export default DashboardSidebar
