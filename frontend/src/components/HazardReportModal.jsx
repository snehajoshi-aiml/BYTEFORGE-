import { useState } from 'react'

function HazardReportModal({
  draftForm,
  onChangeDraftForm,
  roadSegments = [],
  isOnline = true,
  isSaving,
  onStartPickOnMap,
  onClose,
  onSubmit,
}) {
  const [formError, setFormError] = useState('')
  const [locating, setLocating] = useState(false)

  const handleUseCurrentLocation = () => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setFormError('Browser geolocation is not supported in this environment.')
      return
    }
    setFormError('')
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        onChangeDraftForm((prev) => ({
          ...prev,
          latitude: pos.coords.latitude.toFixed(4),
          longitude: pos.coords.longitude.toFixed(4),
        }))
        setLocating(false)
      },
      (err) => {
        setLocating(false)
        setFormError(`Unable to read current location: ${err.message}`)
      },
      { enableHighAccuracy: true, timeout: 8000 }
    )
  }

  const handleFieldChange = (field) => (event) => {
    onChangeDraftForm((prev) => ({
      ...prev,
      [field]: event.target.value,
    }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setFormError('')

    const latitude = Number(draftForm.latitude)
    const longitude = Number(draftForm.longitude)
    if (!Number.isFinite(latitude) || latitude < -90 || latitude > 90) {
      setFormError('Latitude must be a valid number between -90 and 90.')
      return
    }
    if (!Number.isFinite(longitude) || longitude < -180 || longitude > 180) {
      setFormError('Longitude must be a valid number between -180 and 180.')
      return
    }

    const description = draftForm.description.trim()
    if (description.length < 3) {
      setFormError('Please enter a description of at least 3 characters.')
      return
    }

    const payload = {
      title: draftForm.title.trim(),
      hazard_type: draftForm.hazard_type,
      severity: draftForm.severity,
      latitude,
      longitude,
      description,
      reporter_name: draftForm.reporter_name.trim() || 'Anonymous',
      road_segment_id: draftForm.road_segment_id || null,
      is_demo: true,
    }

    try {
      await onSubmit(payload)
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to submit hazard report.')
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="hazard-report-modal-title"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <div>
            <span className="demo-badge">CITIZEN REPORT · DEMO WORKFLOW</span>
            <h3 id="hazard-report-modal-title">Submit Hazard Report</h3>
          </div>
          <button
            type="button"
            className="modal-close-btn"
            onClick={onClose}
            aria-label="Close"
          >
            ×
          </button>
        </div>

        <div className={isOnline ? 'pending-workflow-note' : 'offline-warning-banner'} role="note">
          {isOnline ? (
            <>
              New reports always start as <strong>Pending (Unverified)</strong> and never affect
              active routing until confirmed by a demo coordinator.
            </>
          ) : (
            <>
              <strong>Offline Mode:</strong> Your report will be saved locally in IndexedDB as{' '}
              <strong>Queued</strong> and automatically submitted as{' '}
              <strong>Pending (Unverified)</strong> when connectivity returns. It will not be
              verified automatically.
            </>
          )}
        </div>

        <form className="shelter-form" onSubmit={handleSubmit} noValidate>
          {formError && (
            <div className="form-error-banner" role="alert">
              {formError}
            </div>
          )}

          <div className="form-grid">
            <label className="form-field form-field--wide">
              <span>Report Title (optional)</span>
              <input
                type="text"
                value={draftForm.title}
                onChange={handleFieldChange('title')}
                placeholder="e.g., Oak Street Underpass Standing Water (Demo)"
              />
            </label>

            <label className="form-field">
              <span>Hazard Type *</span>
              <select
                value={draftForm.hazard_type}
                onChange={handleFieldChange('hazard_type')}
              >
                <option value="flooded_road">Flooded Road</option>
                <option value="waterlogged_street">Waterlogged Street</option>
                <option value="blocked_bridge">Blocked Bridge</option>
                <option value="power_line">Downed Power Line</option>
                <option value="damaged_road">Damaged Road</option>
                <option value="other_obstruction">Emergency Obstruction</option>
              </select>
            </label>

            <label className="form-field">
              <span>Reported Severity *</span>
              <select
                value={draftForm.severity}
                onChange={handleFieldChange('severity')}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </label>

            <label className="form-field">
              <span>Latitude *</span>
              <input
                type="number"
                step="0.0001"
                value={draftForm.latitude}
                onChange={handleFieldChange('latitude')}
                required
              />
            </label>

            <label className="form-field">
              <span>Longitude *</span>
              <input
                type="number"
                step="0.0001"
                value={draftForm.longitude}
                onChange={handleFieldChange('longitude')}
                required
              />
            </label>

            <div className="form-field form-field--wide map-pick-row">
              <span className="field-hint">
                Enter coordinates, pick on map, or use browser geolocation.
              </span>
              <div className="card-actions">
                <button
                  type="button"
                  className="btn-secondary btn-sm"
                  onClick={handleUseCurrentLocation}
                  disabled={locating}
                >
                  {locating ? 'Locating...' : 'Use Current Location'}
                </button>
                <button
                  type="button"
                  className="btn-secondary btn-sm"
                  onClick={onStartPickOnMap}
                >
                  Pick Location on Map
                </button>
              </div>
            </div>

            <label className="form-field form-field--wide">
              <span>Affected Synthetic Road Segment (optional)</span>
              <select
                value={draftForm.road_segment_id || ''}
                onChange={handleFieldChange('road_segment_id')}
              >
                <option value="">None (Coordinate only — will not auto-block roads)</option>
                {roadSegments.map((seg) => (
                  <option key={seg.id} value={seg.id}>
                    {seg.id} — {seg.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="form-field form-field--wide">
              <span>Description *</span>
              <textarea
                rows={3}
                value={draftForm.description}
                onChange={handleFieldChange('description')}
                placeholder="Describe observed water depth, bridge obstruction, or downed power hazard..."
                required
              />
            </label>

            <label className="form-field form-field--wide">
              <span>Reporter Name or Anonymous ID</span>
              <input
                type="text"
                value={draftForm.reporter_name}
                onChange={handleFieldChange('reporter_name')}
                placeholder="Leave blank to submit as Anonymous"
              />
            </label>
          </div>

          <div className="modal-actions">
            <button
              type="button"
              className="btn-secondary"
              onClick={onClose}
              disabled={isSaving}
            >
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={isSaving}>
              {isSaving
                ? 'Saving...'
                : isOnline
                  ? 'Submit Pending Report'
                  : 'Save Offline to Queue'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

export default HazardReportModal
