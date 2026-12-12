import { useState } from 'react'
import { DEMO_DATA_DISCLAIMER } from '../data/demoOperationsData'
import LiveSituationPanel from './LiveSituationPanel'

function formatTimestamp(isoString) {
  if (!isoString) return 'Unknown'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleString()
}

function OperationsDashboardPanel({
  stats,
  alerts,
  isOnline,
  loading,
  error,
  onRefresh,
  onCreateAlert,
  onAcknowledgeAlert,
  onResolveAlert,
}) {
  const [newTitle, setNewTitle] = useState('')
  const [newMessage, setNewMessage] = useState('')
  const [newSeverity, setNewSeverity] = useState('warning')
  const [newCategory, setNewCategory] = useState('flood')
  const [newArea, setNewArea] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState('')

  const handleIssueAlert = async (event) => {
    event.preventDefault()
    setFormError('')
    if (!newTitle.trim() || newMessage.trim().length < 3) {
      setFormError('Alert title and message (at least 3 characters) are required.')
      return
    }
    setSubmitting(true)
    try {
      await onCreateAlert({
        title: newTitle.trim(),
        message: newMessage.trim(),
        severity: newSeverity,
        category: newCategory,
        affected_area: newArea.trim(),
        is_demo: true,
      })
      setNewTitle('')
      setNewMessage('')
      setNewArea('')
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to issue alert.')
    } finally {
      setSubmitting(false)
    }
  }

  const [greeting] = useState(() => {
    const hour = new Date().getHours()
    return hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'
  })

  return (
    <section className="shelter-manager-page" aria-label="Emergency operations dashboard and alerts">
      <div className="manager-header-bar">
        <div>
          <div className="manager-title-row">
            <h2>{greeting} — Emergency Operations Overview</h2>
          </div>
          <p className="manager-subtitle">{DEMO_DATA_DISCLAIMER}</p>
        </div>

        <button
          type="button"
          className="btn-secondary"
          onClick={onRefresh}
          disabled={!isOnline || loading}
        >
          {loading ? 'Refreshing...' : 'Refresh Stats'}
        </button>
      </div>

      <LiveSituationPanel isOnline={isOnline} />

      {!isOnline && (
        <div className="offline-warning-banner" role="alert">
          <strong>Offline Mode:</strong> Live dashboard statistics and alert actions require
          FastAPI backend connectivity.
        </div>
      )}

      {error && (
        <div className="form-error-banner" role="alert">
          {error}
        </div>
      )}

      {stats && (
        <div className="offline-cache-grid">
          <article className="manager-kpi">
            <span>Shelters (Open / Full / Closed)</span>
            <strong>
              {stats.shelters.open} / {stats.shelters.full} / {stats.shelters.closed}
            </strong>
            <small className="cache-meta">Total: {stats.shelters.total}</small>
          </article>
          <article className="manager-kpi manager-kpi--highlight">
            <span>Available / Total Beds</span>
            <strong>
              {stats.shelters.available_beds} / {stats.shelters.total_beds}
            </strong>
            <small className="cache-meta">Occupancy: {stats.shelters.occupancy_rate}%</small>
          </article>
          <article className="manager-kpi">
            <span>Hazards (Pending / Verified)</span>
            <strong>
              {stats.hazards.pending} / {stats.hazards.verified}
            </strong>
            <small className="cache-meta">
              Critical: {stats.hazards.by_severity?.critical ?? 0}
            </small>
          </article>
          <article className="manager-kpi">
            <span>Roads (Passable / Blocked)</span>
            <strong>
              {stats.roads.accessible_segments} / {stats.roads.blocked_segments}
            </strong>
            <small className="cache-meta">Nodes: {stats.roads.total_nodes}</small>
          </article>
          <article className="manager-kpi">
            <span>Active Emergency Alerts</span>
            <strong>{stats.alerts.active}</strong>
            <small className="cache-meta">
              Critical Active: {stats.alerts.critical_active}
            </small>
          </article>
        </div>
      )}

      <section className="offline-section-card" aria-label="Issue emergency alert">
        <h3>Issue Emergency Alert (Demo)</h3>
        {formError && (
          <div className="form-error-banner" role="alert">
            {formError}
          </div>
        )}
        <form className="form-grid" onSubmit={handleIssueAlert} noValidate>
          <label className="form-field">
            <span>Alert Title *</span>
            <input
              type="text"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="e.g., Unkal Nala Overflow Advisory (Demo)"
              disabled={!isOnline || submitting}
            />
          </label>
          <label className="form-field">
            <span>Affected Area</span>
            <input
              type="text"
              value={newArea}
              onChange={(e) => setNewArea(e.target.value)}
              placeholder="e.g., Vidyanagar — Hubballi"
              disabled={!isOnline || submitting}
            />
          </label>
          <label className="form-field">
            <span>Severity</span>
            <select
              value={newSeverity}
              onChange={(e) => setNewSeverity(e.target.value)}
              disabled={!isOnline || submitting}
            >
              <option value="info">Info</option>
              <option value="advisory">Advisory</option>
              <option value="warning">Warning</option>
              <option value="critical">Critical</option>
            </select>
          </label>
          <label className="form-field">
            <span>Category</span>
            <select
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
              disabled={!isOnline || submitting}
            >
              <option value="flood">Flood</option>
              <option value="evacuation">Evacuation</option>
              <option value="shelter">Shelter</option>
              <option value="infrastructure">Infrastructure</option>
              <option value="weather">Weather</option>
              <option value="general">General</option>
            </select>
          </label>
          <label className="form-field form-field--wide">
            <span>Alert Message *</span>
            <textarea
              rows={2}
              value={newMessage}
              onChange={(e) => setNewMessage(e.target.value)}
              placeholder="Concise operational guidance..."
              disabled={!isOnline || submitting}
            />
          </label>
          <div className="form-field--wide">
            <button
              type="submit"
              className="btn-primary btn-sm"
              disabled={!isOnline || submitting}
            >
              {submitting ? 'Issuing...' : 'Issue Alert'}
            </button>
          </div>
        </form>
      </section>

      <section className="offline-section-card" aria-label="Emergency alerts list">
        <h3>Emergency Alerts ({alerts.length})</h3>
        {alerts.length === 0 ? (
          <div className="empty-state">No emergency alerts recorded.</div>
        ) : (
          <div className="shelter-cards-grid">
            {alerts.map((alert) => (
              <article key={alert.id} className="shelter-card">
                <div className="shelter-card-badges">
                  <span className="status-badge" style={{ backgroundColor: '#e2e8f0', color: '#0f172a' }}>
                    {alert.status.toUpperCase()}
                  </span>
                  <span className="demo-tag-pill">{alert.severity.toUpperCase()}</span>
                  <span className="status-time">{alert.category}</span>
                </div>
                <h3>{alert.title}</h3>
                {alert.affected_area && (
                  <p className="shelter-sector">Area: {alert.affected_area}</p>
                )}
                <p className="hazard-card-desc">{alert.message}</p>
                <div className="shelter-card-footer">
                  <span className="updated-meta">
                    Issued: {formatTimestamp(alert.created_at)}
                  </span>
                  <div className="card-actions">
                    {alert.status === 'active' && (
                      <button
                        type="button"
                        className="btn-secondary btn-sm"
                        disabled={!isOnline}
                        onClick={() => onAcknowledgeAlert(alert.id)}
                      >
                        Acknowledge
                      </button>
                    )}
                    {alert.status !== 'resolved' && (
                      <button
                        type="button"
                        className="btn-primary btn-sm"
                        disabled={!isOnline}
                        onClick={() => onResolveAlert(alert.id)}
                      >
                        Resolve
                      </button>
                    )}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </section>
  )
}

export default OperationsDashboardPanel
