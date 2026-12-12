import { useMemo, useState } from 'react'
import {
  assignVolunteer,
  createSosRequest,
  updateVolunteerTaskStatus,
} from '../api/client'

export default function SosVolunteerPanel({
  user,
  sosRequests = [],
  volunteers = [],
  onRefresh,
  isOffline,
}) {
  const [latitude, setLatitude] = useState('15.3647')
  const [longitude, setLongitude] = useState('75.1240')
  const [headcount, setHeadcount] = useState('2')
  const [urgency, setUrgency] = useState('high')
  const [medicalNeeds, setMedicalNeeds] = useState('')
  const [contactInfo, setContactInfo] = useState('')
  const [selectedVolunteerBySos, setSelectedVolunteerBySos] = useState({})
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [priorityFilter, setPriorityFilter] = useState('all')
  const [selectedIncident, setSelectedIncident] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [locating, setLocating] = useState(false)
  const [feedback, setFeedback] = useState('')
  const [error, setError] = useState('')

  const role = user?.role || 'guest'
  const isCoordinator = role === 'emergency_coordinator'
  const isVolunteer = role === 'rescue_volunteer'

  const summary = useMemo(() => {
    const activeSos = sosRequests.filter((s) => s.status !== 'resolved').length
    const criticalSos = sosRequests.filter(
      (s) => s.urgency === 'critical' && s.status !== 'resolved'
    ).length
    const resolvedSos = sosRequests.filter((s) => s.status === 'resolved').length
    const availableVols = volunteers.filter((v) => v.availability === 'available').length
    const assignedVols = volunteers.filter((v) => v.availability !== 'available').length
    return { activeSos, criticalSos, resolvedSos, availableVols, assignedVols }
  }, [sosRequests, volunteers])

  const filteredSos = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return sosRequests.filter((sos) => {
      if (statusFilter !== 'all' && sos.status !== statusFilter) return false
      if (priorityFilter !== 'all' && sos.urgency !== priorityFilter) return false
      if (!q) return true
      return (
        String(sos.id).includes(q) ||
        (sos.medical_needs || '').toLowerCase().includes(q) ||
        (sos.contact_info || '').toLowerCase().includes(q)
      )
    })
  }, [priorityFilter, searchQuery, sosRequests, statusFilter])

  const availableVolunteers = useMemo(
    () => volunteers.filter((v) => v.availability === 'available'),
    [volunteers]
  )

  const handleUseCurrentLocation = () => {
    if (!navigator.geolocation) {
      setError('Geolocation is not supported by this browser.')
      return
    }
    setLocating(true)
    setError('')
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(pos.coords.latitude.toFixed(4))
        setLongitude(pos.coords.longitude.toFixed(4))
        setLocating(false)
      },
      () => {
        setError('Unable to retrieve current location. Please enter coordinates manually.')
        setLocating(false)
      }
    )
  }

  const handleSubmitSos = async (e) => {
    e.preventDefault()
    setError('')
    setFeedback('')
    if (!user) {
      setError('Please sign in to submit an SOS rescue request.')
      return
    }
    const lat = Number(latitude)
    const lon = Number(longitude)
    const count = Number(headcount)
    if (!Number.isFinite(lat) || lat < -90 || lat > 90) {
      setError('Latitude must be between -90 and 90.')
      return
    }
    if (!Number.isFinite(lon) || lon < -180 || lon > 180) {
      setError('Longitude must be between -180 and 180.')
      return
    }
    if (!Number.isInteger(count) || count < 1 || count > 500) {
      setError('People stranded must be a whole number between 1 and 500.')
      return
    }

    setSubmitting(true)
    try {
      await createSosRequest({
        latitude: lat,
        longitude: lon,
        headcount: count,
        urgency,
        medical_needs: medicalNeeds.trim() || 'None specified',
        contact_info: contactInfo.trim() || user.email,
      })
      setFeedback('SOS rescue request submitted.')
      setMedicalNeeds('')
      onRefresh?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit SOS request.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleAssign = async (sosId) => {
    const volunteerId = selectedVolunteerBySos[sosId]
    if (!volunteerId) {
      setError('Select an available volunteer before assigning.')
      return
    }
    setError('')
    setFeedback('')
    try {
      await assignVolunteer(Number(volunteerId), sosId)
      setFeedback(`Volunteer #${volunteerId} assigned to SOS #${sosId}.`)
      onRefresh?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to assign volunteer.')
    }
  }

  const handleTaskStatus = async (volunteerId, status) => {
    setError('')
    setFeedback('')
    try {
      await updateVolunteerTaskStatus(volunteerId, status)
      setFeedback(`Task status updated to ${status.replace('_', ' ')}.`)
      onRefresh?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to update task status.')
    }
  }

  return (
    <section className="sos-command-centre" aria-label="Emergency Response Centre">
      <header className="sos-header-bar">
        <div>
          <h2>Emergency Response Centre</h2>
          <p className="manager-subtitle">
            Monitor rescue requests and coordinate field volunteers.
          </p>
        </div>
        <div className="sos-header-meta">
          <span className={`badge ${isOffline ? 'urgency-critical' : 'status-online-pill'}`}>
            {isOffline ? 'Offline' : 'Live Sync Ready'}
          </span>
          <span className="sim-badge">SIMULATED DISPATCH</span>
        </div>
      </header>

      <div className="sos-kpi-strip">
        <div className="sos-kpi-card">
          <span className="sos-kpi-label">Active SOS Requests</span>
          <strong className="sos-kpi-value">{summary.activeSos}</strong>
        </div>
        <div className="sos-kpi-card sos-kpi-critical">
          <span className="sos-kpi-label">Critical Requests</span>
          <strong className="sos-kpi-value">{summary.criticalSos}</strong>
        </div>
        <div className="sos-kpi-card">
          <span className="sos-kpi-label">Volunteers Available</span>
          <strong className="sos-kpi-value">{summary.availableVols}</strong>
        </div>
        <div className="sos-kpi-card">
          <span className="sos-kpi-label">Volunteers Assigned</span>
          <strong className="sos-kpi-value">{summary.assignedVols}</strong>
        </div>
        <div className="sos-kpi-card">
          <span className="sos-kpi-label">Resolved Requests</span>
          <strong className="sos-kpi-value">{summary.resolvedSos}</strong>
        </div>
      </div>

      {isOffline && (
        <div className="auth-alert error" role="alert">
          Offline mode: SOS submissions and volunteer dispatch require backend connectivity.
        </div>
      )}
      {error && (
        <div className="auth-alert error" role="alert">
          {error}
        </div>
      )}
      {feedback && (
        <div className="auth-alert success" role="status">
          {feedback}
        </div>
      )}

      <div className="sos-main-grid">
        <div className="sos-left-column">
          <form onSubmit={handleSubmitSos} className="panel-card sos-form-card" noValidate>
            <div className="panel-header">
              <h3>Submit SOS Request</h3>
              <button
                type="button"
                className="btn-secondary"
                onClick={handleUseCurrentLocation}
                disabled={locating}
              >
                {locating ? 'Locating...' : 'Use Current Location'}
              </button>
            </div>

            <div className="form-grid-2">
              <label className="sos-field">
                <span>Latitude</span>
                <input
                  type="number"
                  step="0.0001"
                  value={latitude}
                  onChange={(e) => setLatitude(e.target.value)}
                  required
                />
              </label>
              <label className="sos-field">
                <span>Longitude</span>
                <input
                  type="number"
                  step="0.0001"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  required
                />
              </label>
              <label className="sos-field">
                <span>People Stranded</span>
                <input
                  type="number"
                  min="1"
                  max="500"
                  value={headcount}
                  onChange={(e) => setHeadcount(e.target.value)}
                  required
                />
              </label>
              <label className="sos-field">
                <span>Urgency</span>
                <select value={urgency} onChange={(e) => setUrgency(e.target.value)}>
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="critical">Critical</option>
                </select>
              </label>
            </div>

            <label className="sos-field">
              <span>Medical Needs</span>
              <input
                type="text"
                value={medicalNeeds}
                onChange={(e) => setMedicalNeeds(e.target.value)}
                placeholder="e.g. Insulin, elderly mobility assistance"
              />
            </label>

            <label className="sos-field">
              <span>Contact Information</span>
              <input
                type="text"
                value={contactInfo}
                onChange={(e) => setContactInfo(e.target.value)}
                placeholder="Phone number or email"
              />
            </label>

            <button type="submit" className="auth-submit-btn" disabled={submitting || isOffline}>
              {submitting ? 'Submitting...' : 'Submit SOS Request'}
            </button>
          </form>

          <div className="panel-card">
            <div className="panel-header">
              <h3>Volunteer Dispatch ({volunteers.length})</h3>
            </div>
            {volunteers.length === 0 ? (
              <p className="empty-state">No volunteers registered.</p>
            ) : (
              <div className="sos-card-list">
                {volunteers.map((v) => (
                  <article key={v.id} className="sos-incident-card">
                    <div className="entity-item-top">
                      <strong>{v.name}</strong>
                      <span
                        className={`badge ${
                          v.availability === 'available' ? 'status-online-pill' : 'urgency-medium'
                        }`}
                      >
                        {v.availability}
                      </span>
                    </div>
                    <p className="sos-card-meta">
                      Skills: {v.skills} · Task: <strong>{v.task_status}</strong>
                      {v.assigned_sos_id ? ` (SOS #${v.assigned_sos_id})` : ''}
                    </p>
                    {(isVolunteer || isCoordinator) && v.assigned_sos_id && (
                      <div className="inline-action-row">
                        <button
                          type="button"
                          className="btn-secondary"
                          onClick={() => handleTaskStatus(v.id, 'in_progress')}
                          disabled={isOffline || v.task_status === 'in_progress'}
                        >
                          Start Task
                        </button>
                        <button
                          type="button"
                          className="btn-secondary"
                          onClick={() => handleTaskStatus(v.id, 'completed')}
                          disabled={isOffline || v.task_status === 'completed'}
                        >
                          Complete
                        </button>
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="panel-card sos-right-column">
          <div className="panel-header">
            <h3>Active SOS Requests ({filteredSos.length})</h3>
          </div>

          <div className="sos-filters-row">
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search ID, medical needs, contact..."
              aria-label="Search SOS requests"
            />
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter by status"
            >
              <option value="all">All Statuses</option>
              <option value="open">Open</option>
              <option value="assigned">Assigned</option>
              <option value="resolved">Resolved</option>
            </select>
            <select
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
              aria-label="Filter by priority"
            >
              <option value="all">All Priorities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>

          {filteredSos.length === 0 ? (
            <p className="empty-state">No SOS requests match the current filters.</p>
          ) : (
            <div className="sos-card-list">
              {filteredSos.map((sos) => (
                <article
                  key={sos.id}
                  className={`sos-incident-card sos-border-${sos.urgency}`}
                >
                  <div className="entity-item-top">
                    <button
                      type="button"
                      className="sos-id-link"
                      onClick={() => setSelectedIncident(sos)}
                    >
                      SOS #{sos.id} · {sos.headcount} people
                    </button>
                    <span className={`badge urgency-${sos.urgency}`}>{sos.urgency}</span>
                  </div>
                  <p className="sos-card-meta">
                    Status: <strong>{sos.status}</strong> · Location: {sos.latitude.toFixed(4)},{' '}
                    {sos.longitude.toFixed(4)}
                  </p>
                  {sos.medical_needs && (
                    <p className="sos-card-meta">Medical: {sos.medical_needs}</p>
                  )}
                  {isCoordinator && sos.status === 'open' && (
                    <div className="inline-action-row">
                      <select
                        value={selectedVolunteerBySos[sos.id] || ''}
                        onChange={(e) =>
                          setSelectedVolunteerBySos((prev) => ({
                            ...prev,
                            [sos.id]: e.target.value,
                          }))
                        }
                        aria-label={`Select volunteer for SOS #${sos.id}`}
                      >
                        <option value="">Select available volunteer...</option>
                        {availableVolunteers.map((v) => (
                          <option key={v.id} value={v.id}>
                            {v.name} ({v.skills})
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => handleAssign(sos.id)}
                        disabled={isOffline}
                      >
                        Assign
                      </button>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </div>
      </div>

      {selectedIncident && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Incident details">
          <div className="auth-card">
            <div className="entity-item-top">
              <h3>SOS Incident #{selectedIncident.id}</h3>
              <span className={`badge urgency-${selectedIncident.urgency}`}>
                {selectedIncident.urgency}
              </span>
            </div>
            <p>
              <strong>People Stranded:</strong> {selectedIncident.headcount}
            </p>
            <p>
              <strong>Status:</strong> {selectedIncident.status}
            </p>
            <p>
              <strong>Coordinates:</strong> {selectedIncident.latitude.toFixed(4)},{' '}
              {selectedIncident.longitude.toFixed(4)}
            </p>
            <p>
              <strong>Medical Needs:</strong> {selectedIncident.medical_needs || 'None specified'}
            </p>
            <p>
              <strong>Contact:</strong> {selectedIncident.contact_info || 'Not provided'}
            </p>
            <button
              type="button"
              className="auth-submit-btn"
              onClick={() => setSelectedIncident(null)}
            >
              Close Details
            </button>
          </div>
        </div>
      )}
    </section>
  )
}
