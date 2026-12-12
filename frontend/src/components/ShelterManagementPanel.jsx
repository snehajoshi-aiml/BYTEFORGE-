import { useMemo, useState } from 'react'
import { DEMO_DATA_DISCLAIMER } from '../data/demoOperationsData'
import { SHELTER_STYLES, getShelterVisualKey } from '../utils/mapIcons'
import ShelterFormModal from './ShelterFormModal'

const STATUS_FILTER_OPTIONS = [
  { key: 'all', label: 'All' },
  { key: 'open', label: 'Open' },
  { key: 'full', label: 'Full' },
  { key: 'closed', label: 'Closed' },
]

function formatTimestamp(isoString) {
  if (!isoString) return 'Unknown'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleString()
}

function ShelterManagementPanel({
  shelters,
  isOnline = true,
  loading,
  error,
  statusFilter,
  searchQuery,
  onStatusFilterChange,
  onSearchQueryChange,
  onRefresh,
  onCreateShelter,
  onUpdateShelter,
  onDeleteShelter,
  onViewOnMap,
}) {
  const [isAuthorizedCoordinator, setIsAuthorizedCoordinator] = useState(true)
  const [modalState, setModalState] = useState({ open: false, shelter: null })
  const [isSaving, setIsSaving] = useState(false)
  const [busyShelterId, setBusyShelterId] = useState(null)
  const [confirmDeleteId, setConfirmDeleteId] = useState(null)
  const [actionError, setActionError] = useState('')

  const summary = useMemo(() => {
    const totalBeds = shelters.reduce((sum, s) => sum + s.total_beds, 0)
    const occupiedBeds = shelters.reduce((sum, s) => sum + s.occupied_beds, 0)
    const availableBeds = shelters.reduce((sum, s) => sum + s.available_beds, 0)
    return {
      count: shelters.length,
      totalBeds,
      occupiedBeds,
      availableBeds,
    }
  }, [shelters])

  const handleOpenCreate = () => {
    setActionError('')
    setModalState({ open: true, shelter: null })
  }

  const handleOpenEdit = (shelter) => {
    setActionError('')
    setModalState({ open: true, shelter })
  }

  const handleCloseModal = () => {
    if (isSaving) return
    setModalState({ open: false, shelter: null })
  }

  const handleModalSubmit = async (payload) => {
    setIsSaving(true)
    setActionError('')
    try {
      if (modalState.shelter) {
        await onUpdateShelter(modalState.shelter.id, payload)
      } else {
        await onCreateShelter(payload)
      }
      setModalState({ open: false, shelter: null })
    } finally {
      setIsSaving(false)
    }
  }

  const handleQuickStatusChange = async (shelter, nextStatus) => {
    if (!isAuthorizedCoordinator || shelter.operational_status === nextStatus) return
    setActionError('')
    setBusyShelterId(shelter.id)
    try {
      await onUpdateShelter(shelter.id, { operational_status: nextStatus })
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Status update failed.')
    } finally {
      setBusyShelterId(null)
    }
  }

  const handleConfirmDelete = async (shelterId) => {
    setActionError('')
    setBusyShelterId(shelterId)
    try {
      await onDeleteShelter(shelterId)
      setConfirmDeleteId(null)
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to delete shelter.')
    } finally {
      setBusyShelterId(null)
    }
  }

  return (
    <section className="shelter-manager-page" aria-label="Shelter management system">
      <div className="manager-header-bar">
        <div>
          <div className="manager-title-row">
            <h2>Shelter Coordination &amp; Resource Management</h2>
            <span className="demo-badge">SYNTHETIC DEMO DATA</span>
          </div>
          <p className="manager-subtitle">{DEMO_DATA_DISCLAIMER}</p>
        </div>

        <div className="manager-header-actions">
          <div className="role-switch" role="group" aria-label="Demo operator role">
            <span className="role-switch-label">Demo Role:</span>
            <button
              type="button"
              className={`role-btn ${isAuthorizedCoordinator ? 'role-btn--active' : ''}`}
              onClick={() => setIsAuthorizedCoordinator(true)}
            >
              Authorized Coordinator
            </button>
            <button
              type="button"
              className={`role-btn ${!isAuthorizedCoordinator ? 'role-btn--active' : ''}`}
              onClick={() => setIsAuthorizedCoordinator(false)}
            >
              Viewer (Read-Only Status)
            </button>
          </div>

          <button
            type="button"
            className="btn-primary"
            onClick={handleOpenCreate}
            disabled={!isOnline}
            title={isOnline ? 'Register a new shelter' : 'Reconnect to modify shelters'}
          >
            + Register Shelter
          </button>
        </div>
      </div>

      {!isOnline && (
        <div className="offline-warning-banner" role="alert">
          <strong>Offline Mode:</strong> Showing cached shelter inventory and resources. Registering,
          editing, deleting, and status changes require backend connectivity.
        </div>
      )}

      <div className="manager-kpi-strip">
        <div className="manager-kpi">
          <span>Matching Shelters</span>
          <strong>{summary.count}</strong>
        </div>
        <div className="manager-kpi">
          <span>Total Bed Capacity</span>
          <strong>{summary.totalBeds}</strong>
        </div>
        <div className="manager-kpi">
          <span>Occupied Beds</span>
          <strong>{summary.occupiedBeds}</strong>
        </div>
        <div className="manager-kpi manager-kpi--highlight">
          <span>Available Beds</span>
          <strong>{summary.availableBeds}</strong>
        </div>
      </div>

      <div className="manager-toolbar">
        <div className="search-box">
          <input
            type="search"
            value={searchQuery}
            onChange={(event) => onSearchQueryChange(event.target.value)}
            placeholder="Search shelters by name or sector..."
            aria-label="Search shelters by name or sector"
          />
        </div>

        <div className="status-filter-pills" role="group" aria-label="Filter by operational status">
          {STATUS_FILTER_OPTIONS.map((opt) => (
            <button
              key={opt.key}
              type="button"
              className={`filter-pill ${statusFilter === opt.key ? 'filter-pill--active' : ''}`}
              onClick={() => onStatusFilterChange(opt.key)}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          className="btn-secondary"
          onClick={onRefresh}
          disabled={!isOnline || loading}
        >
          {loading ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      {(error || actionError) && (
        <div className="form-error-banner" role="alert">
          {error || actionError}
        </div>
      )}

      {!isAuthorizedCoordinator && (
        <div className="role-notice" role="note">
          Viewer mode active: operational status controls are locked. Switch to{' '}
          <strong>Authorized Coordinator</strong> above to change shelter status.
        </div>
      )}

      {loading && shelters.length === 0 ? (
        <div className="empty-state">Loading shelters from SQLite backend...</div>
      ) : shelters.length === 0 ? (
        <div className="empty-state">
          No shelters match the current filters. Try clearing your search or register a new shelter.
        </div>
      ) : (
        <div className="shelter-cards-grid">
          {shelters.map((shelter) => {
            const visualKey = getShelterVisualKey(shelter)
            const style = SHELTER_STYLES[visualKey] || SHELTER_STYLES.open
            const occupancyPct =
              shelter.total_beds > 0
                ? Math.min(100, Math.round((shelter.occupied_beds / shelter.total_beds) * 100))
                : 0
            const isBusy = busyShelterId === shelter.id

            return (
              <article key={shelter.id} className="shelter-card">
                <div className="shelter-card-top">
                  <div>
                    <div className="shelter-card-badges">
                      <span
                        className="status-badge"
                        style={{ color: style.color, backgroundColor: style.ring }}
                      >
                        {shelter.operational_status.toUpperCase()}
                      </span>
                      {shelter.is_demo && <span className="demo-tag-pill">Synthetic Demo</span>}
                    </div>
                    <h3>{shelter.name}</h3>
                    <p className="shelter-sector">{shelter.sector || 'Unspecified Sector'}</p>
                  </div>
                  <button
                    type="button"
                    className="text-action-btn"
                    onClick={() => onViewOnMap(shelter)}
                  >
                    Show on Map
                  </button>
                </div>

                <div className="capacity-block">
                  <div className="capacity-numbers">
                    <span>
                      Occupancy: <strong>{shelter.occupied_beds}</strong> / {shelter.total_beds} (
                      {occupancyPct}%)
                    </span>
                    <span className="available-highlight" style={{ color: style.color }}>
                      {shelter.available_beds} available
                    </span>
                  </div>
                  <div className="capacity-bar-track" aria-hidden="true">
                    <div
                      className="capacity-bar-fill"
                      style={{ width: `${occupancyPct}%`, backgroundColor: style.color }}
                    />
                  </div>
                </div>

                <div className="resources-grid">
                  <div className="resource-stat">
                    <span>Food</span>
                    <strong>{shelter.resources?.food_units ?? 0} units</strong>
                  </div>
                  <div className="resource-stat">
                    <span>Water</span>
                    <strong>{shelter.resources?.water_liters ?? 0} L</strong>
                  </div>
                  <div className="resource-stat">
                    <span>Medical Kits</span>
                    <strong>{shelter.resources?.medical_kits ?? 0}</strong>
                  </div>
                </div>

                {shelter.facilities?.length > 0 && (
                  <ul className="facility-chips">
                    {shelter.facilities.map((facility) => (
                      <li key={facility}>{facility}</li>
                    ))}
                  </ul>
                )}

                <div className="status-control-row">
                  <span className="status-control-label">Status:</span>
                  <div className="status-btn-group">
                    {['open', 'full', 'closed'].map((statusOpt) => (
                      <button
                        key={statusOpt}
                        type="button"
                        disabled={!isOnline || !isAuthorizedCoordinator || isBusy}
                        className={`mini-status-btn ${
                          shelter.operational_status === statusOpt
                            ? 'mini-status-btn--active'
                            : ''
                        }`}
                        onClick={() => handleQuickStatusChange(shelter, statusOpt)}
                        title={
                          !isOnline
                            ? 'Server connection required to update status'
                            : isAuthorizedCoordinator
                              ? `Set operational status to ${statusOpt}`
                              : 'Authorized Coordinator demo role required'
                        }
                      >
                        {statusOpt.toUpperCase()}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="shelter-card-footer">
                  <span className="updated-meta">
                    Updated: {formatTimestamp(shelter.last_updated)}
                  </span>
                  <div className="card-actions">
                    <button
                      type="button"
                      className="btn-secondary btn-sm"
                      onClick={() => handleOpenEdit(shelter)}
                      disabled={!isOnline || isBusy}
                    >
                      Edit
                    </button>
                    {confirmDeleteId === shelter.id ? (
                      <>
                        <button
                          type="button"
                          className="btn-danger btn-sm"
                          onClick={() => handleConfirmDelete(shelter.id)}
                          disabled={!isOnline || isBusy}
                        >
                          {isBusy ? 'Deleting...' : 'Confirm'}
                        </button>
                        <button
                          type="button"
                          className="btn-secondary btn-sm"
                          onClick={() => setConfirmDeleteId(null)}
                          disabled={isBusy}
                        >
                          Cancel
                        </button>
                      </>
                    ) : (
                      <button
                        type="button"
                        className="btn-danger-outline btn-sm"
                        onClick={() => setConfirmDeleteId(shelter.id)}
                        disabled={!isOnline || isBusy}
                      >
                        Delete
                      </button>
                    )}
                  </div>
                </div>
              </article>
            )
          })}
        </div>
      )}

      {modalState.open && (
        <ShelterFormModal
          shelter={modalState.shelter}
          isAuthorizedCoordinator={isAuthorizedCoordinator}
          isSaving={isSaving}
          onClose={handleCloseModal}
          onSubmit={handleModalSubmit}
        />
      )}
    </section>
  )
}

export default ShelterManagementPanel
