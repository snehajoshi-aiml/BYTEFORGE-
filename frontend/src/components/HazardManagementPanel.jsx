import { useMemo, useState } from 'react'
import { DEMO_DATA_DISCLAIMER } from '../data/demoOperationsData'
import {
  HAZARD_SEVERITY_STYLES,
  HAZARD_STATUS_META,
  HAZARD_TYPE_META,
} from '../utils/mapIcons'

const STATUS_TABS = [
  { key: 'all', label: 'All' },
  { key: 'pending', label: 'Pending' },
  { key: 'verified', label: 'Verified' },
  { key: 'cleared', label: 'Cleared' },
  { key: 'rejected', label: 'Rejected' },
]

function formatTimestamp(isoString) {
  if (!isoString) return 'Unknown'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleString()
}

function HazardManagementPanel({
  allHazards,
  hazards,
  roadSegments = [],
  isOnline = true,
  loading,
  error,
  statusFilter,
  severityFilter,
  typeFilter,
  onStatusFilterChange,
  onSeverityFilterChange,
  onTypeFilterChange,
  onRefresh,
  onOpenReportModal,
  onVerifyHazard,
  onRejectHazard,
  onClearHazard,
  onViewOnMap,
  feedbackNotice,
  onDismissFeedback,
}) {
  const [isAuthorizedCoordinator, setIsAuthorizedCoordinator] = useState(true)
  const [notesByHazardId, setNotesByHazardId] = useState({})
  const [segmentByHazardId, setSegmentByHazardId] = useState({})
  const [busyHazardId, setBusyHazardId] = useState(null)
  const [actionError, setActionError] = useState('')

  const counts = useMemo(() => {
    return {
      all: allHazards.length,
      pending: allHazards.filter((h) => h.status === 'pending').length,
      verified: allHazards.filter((h) => h.status === 'verified').length,
      cleared: allHazards.filter((h) => h.status === 'cleared').length,
      rejected: allHazards.filter((h) => h.status === 'rejected').length,
    }
  }, [allHazards])

  const handleNotesChange = (hazardId, value) => {
    setNotesByHazardId((prev) => ({
      ...prev,
      [hazardId]: value,
    }))
  }

  const handleSegmentChange = (hazardId, value) => {
    setSegmentByHazardId((prev) => ({
      ...prev,
      [hazardId]: value,
    }))
  }

  const runAction = async (hazard, actionFn) => {
    if (!isAuthorizedCoordinator) return
    setActionError('')
    setBusyHazardId(hazard.id)
    try {
      const notes = (notesByHazardId[hazard.id] || '').trim()
      const selectedSegment =
        segmentByHazardId[hazard.id] !== undefined
          ? segmentByHazardId[hazard.id]
          : hazard.road_segment_id || ''
      await actionFn(hazard.id, {
        reviewer: 'Demo Coordinator',
        notes,
        road_segment_id: selectedSegment || null,
      })
      setNotesByHazardId((prev) => ({ ...prev, [hazard.id]: '' }))
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to update hazard status.')
    } finally {
      setBusyHazardId(null)
    }
  }

  return (
    <section className="shelter-manager-page" aria-label="Hazard reporting and verification console">
      <div className="manager-header-bar">
        <div>
          <div className="manager-title-row">
            <h2>Hazard Reporting &amp; Verification Console</h2>
            <span className="demo-badge">SYNTHETIC DEMO DATA</span>
          </div>
          <p className="manager-subtitle">{DEMO_DATA_DISCLAIMER}</p>
        </div>

        <div className="manager-header-actions">
          <div className="role-switch" role="group" aria-label="Demo verification role">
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
              Citizen / Viewer
            </button>
          </div>

          <button type="button" className="btn-primary" onClick={onOpenReportModal}>
            + Report Hazard
          </button>
        </div>
      </div>

      <div className="role-notice" role="note">
        <strong>Demo Workflow Notice:</strong> The demo role switch is for demonstration only and
        does not provide production authentication or security. Pending and rejected reports never
        affect active routing; only <strong>verified</strong> hazards mapped to a road segment
        block routing.
      </div>

      {!isOnline && (
        <div className="offline-warning-banner" role="alert">
          <strong>Offline Mode:</strong> Showing cached hazard statuses. Coordinator verification,
          rejection, and clearance actions are disabled offline (no server verification has
          occurred). Citizens can still use <strong>+ Report Hazard</strong> to queue reports in
          IndexedDB.
        </div>
      )}

      <div className="manager-kpi-strip">
        <div className="manager-kpi">
          <span>Pending Review</span>
          <strong>{counts.pending}</strong>
        </div>
        <div className="manager-kpi manager-kpi--highlight">
          <span>Verified (Routing Active)</span>
          <strong>{counts.verified}</strong>
        </div>
        <div className="manager-kpi">
          <span>Cleared Hazards</span>
          <strong>{counts.cleared}</strong>
        </div>
        <div className="manager-kpi">
          <span>Rejected Reports</span>
          <strong>{counts.rejected}</strong>
        </div>
      </div>

      <div className="manager-toolbar">
        <div className="status-filter-pills" role="group" aria-label="Filter by report status">
          {STATUS_TABS.map((tab) => (
            <button
              key={tab.key}
              type="button"
              className={`filter-pill ${statusFilter === tab.key ? 'filter-pill--active' : ''}`}
              onClick={() => onStatusFilterChange(tab.key)}
            >
              {tab.label} ({counts[tab.key]})
            </button>
          ))}
        </div>

        <select
          className="toolbar-select"
          value={severityFilter}
          onChange={(event) => onSeverityFilterChange(event.target.value)}
          aria-label="Filter by severity"
        >
          <option value="all">All Severities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>

        <select
          className="toolbar-select"
          value={typeFilter}
          onChange={(event) => onTypeFilterChange(event.target.value)}
          aria-label="Filter by hazard type"
        >
          <option value="all">All Hazard Types</option>
          <option value="flooded_road">Flooded Road</option>
          <option value="waterlogged_street">Waterlogged Street</option>
          <option value="blocked_bridge">Blocked Bridge</option>
          <option value="power_line">Downed Power Line</option>
          <option value="damaged_road">Damaged Road</option>
          <option value="other_obstruction">Emergency Obstruction</option>
        </select>

        <button
          type="button"
          className="btn-secondary"
          onClick={onRefresh}
          disabled={!isOnline || loading}
        >
          {loading ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      {feedbackNotice && (
        <div className="form-success-banner" role="status">
          <span>{feedbackNotice}</span>
          <button
            type="button"
            className="text-action-btn"
            onClick={onDismissFeedback}
          >
            Dismiss
          </button>
        </div>
      )}

      {(error || actionError) && (
        <div className="form-error-banner" role="alert">
          {error || actionError}
        </div>
      )}

      {loading && hazards.length === 0 ? (
        <div className="empty-state">Loading hazard reports from SQLite backend...</div>
      ) : hazards.length === 0 ? (
        <div className="empty-state">
          No hazard reports match the selected filters.
        </div>
      ) : (
        <div className="shelter-cards-grid">
          {hazards.map((hazard) => {
            const severityStyle =
              HAZARD_SEVERITY_STYLES[hazard.severity] || HAZARD_SEVERITY_STYLES.medium
            const typeMeta = HAZARD_TYPE_META[hazard.hazard_type] || {
              label: hazard.hazard_type,
            }
            const statusMeta = HAZARD_STATUS_META[hazard.status] || HAZARD_STATUS_META.pending
            const isBusy = busyHazardId === hazard.id
            const assignedSegment =
              segmentByHazardId[hazard.id] !== undefined
                ? segmentByHazardId[hazard.id]
                : hazard.road_segment_id || ''

            return (
              <article key={hazard.id} className="shelter-card">
                <div className="shelter-card-top">
                  <div>
                    <div className="shelter-card-badges">
                      <span
                        className="status-badge"
                        style={{ color: statusMeta.color, backgroundColor: statusMeta.ring }}
                      >
                        {statusMeta.label.toUpperCase()}
                      </span>
                      <span
                        className="status-badge"
                        style={{
                          color: severityStyle.color,
                          backgroundColor: severityStyle.ring,
                        }}
                      >
                        {hazard.severity.toUpperCase()}
                      </span>
                      {hazard.is_demo && <span className="demo-tag-pill">Synthetic Demo</span>}
                    </div>
                    <h3>{hazard.title}</h3>
                    <p className="shelter-sector">
                      {typeMeta.label} · Reporter: {hazard.reporter_name}
                    </p>
                  </div>

                  {hazard.status !== 'rejected' && (
                    <button
                      type="button"
                      className="text-action-btn"
                      onClick={() => onViewOnMap(hazard)}
                    >
                      Show on Map
                    </button>
                  )}
                </div>

                <p className="hazard-card-desc">{hazard.description}</p>

                <div className="hazard-routing-pill-row">
                  <span
                    className={
                      hazard.affects_routing ? 'status-active' : 'status-cleared'
                    }
                  >
                    {hazard.affects_routing
                      ? hazard.road_segment_id
                        ? `Blocks ${hazard.road_segment_id}`
                        : 'Verified (No Road Linked)'
                      : 'Excluded from Routing'}
                  </span>
                  <span className="popup-coords">
                    {hazard.latitude.toFixed(4)}, {hazard.longitude.toFixed(4)}
                  </span>
                </div>

                {hazard.verified_by && (
                  <div className="verification-meta-box">
                    <div>
                      <strong>Reviewed by:</strong> {hazard.verified_by}
                    </div>
                    {hazard.verified_at && (
                      <div>
                        <strong>Reviewed at:</strong> {formatTimestamp(hazard.verified_at)}
                      </div>
                    )}
                    {hazard.verification_notes && (
                      <div>
                        <strong>Notes:</strong> {hazard.verification_notes}
                      </div>
                    )}
                  </div>
                )}

                {(hazard.status === 'pending' || hazard.status === 'verified') && (
                  <div className="coordinator-action-box">
                    {hazard.status === 'pending' && (
                      <select
                        className="toolbar-select"
                        value={assignedSegment}
                        onChange={(event) => handleSegmentChange(hazard.id, event.target.value)}
                        disabled={!isAuthorizedCoordinator || isBusy}
                        aria-label={`Road segment for hazard ${hazard.id}`}
                      >
                        <option value="">No linked road segment (does not block routing)</option>
                        {roadSegments.map((seg) => (
                          <option key={seg.id} value={seg.id}>
                            {seg.id} — {seg.name}
                          </option>
                        ))}
                      </select>
                    )}

                    <input
                      type="text"
                      className="verification-notes-input"
                      value={notesByHazardId[hazard.id] || ''}
                      onChange={(event) => handleNotesChange(hazard.id, event.target.value)}
                      placeholder={
                        hazard.status === 'pending'
                          ? 'Verification / rejection notes (optional)'
                          : 'Clearance notes (optional)'
                      }
                      disabled={!isAuthorizedCoordinator || isBusy}
                    />

                    <div className="card-actions">
                      {hazard.status === 'pending' && (
                        <>
                          <button
                            type="button"
                            className="btn-primary btn-sm"
                            disabled={!isOnline || !isAuthorizedCoordinator || isBusy}
                            onClick={() => runAction(hazard, onVerifyHazard)}
                          >
                            {isBusy ? 'Working...' : 'Verify'}
                          </button>
                          <button
                            type="button"
                            className="btn-danger-outline btn-sm"
                            disabled={!isOnline || !isAuthorizedCoordinator || isBusy}
                            onClick={() => runAction(hazard, onRejectHazard)}
                          >
                            Reject
                          </button>
                        </>
                      )}

                      {hazard.status === 'verified' && (
                        <button
                          type="button"
                          className="btn-secondary btn-sm"
                          disabled={!isOnline || !isAuthorizedCoordinator || isBusy}
                          onClick={() => runAction(hazard, onClearHazard)}
                        >
                          {isBusy ? 'Working...' : 'Mark Cleared'}
                        </button>
                      )}
                    </div>
                  </div>
                )}

                <div className="shelter-card-footer">
                  <span className="updated-meta">
                    Created: {formatTimestamp(hazard.created_at)}
                  </span>
                  <span className="updated-meta">
                    Updated: {formatTimestamp(hazard.updated_at)}
                  </span>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

export default HazardManagementPanel
