import { useState } from 'react'

function buildInitialForm(shelter) {
  if (!shelter) {
    return {
      name: '',
      sector: '',
      latitude: '28.6280',
      longitude: '77.2240',
      total_beds: '100',
      occupied_beds: '0',
      operational_status: 'open',
      facilitiesText: 'Potable Water, Backup Generator',
      food_units: '250',
      water_liters: '600',
      medical_kits: '20',
    }
  }
  return {
    name: shelter.name,
    sector: shelter.sector || '',
    latitude: String(shelter.latitude),
    longitude: String(shelter.longitude),
    total_beds: String(shelter.total_beds),
    occupied_beds: String(shelter.occupied_beds),
    operational_status: shelter.operational_status,
    facilitiesText: (shelter.facilities || []).join(', '),
    food_units: String(shelter.resources?.food_units ?? 0),
    water_liters: String(shelter.resources?.water_liters ?? 0),
    medical_kits: String(shelter.resources?.medical_kits ?? 0),
  }
}

function ShelterFormModal({
  shelter,
  isAuthorizedCoordinator,
  isSaving,
  onClose,
  onSubmit,
}) {
  const isEditing = Boolean(shelter)
  const [form, setForm] = useState(() => buildInitialForm(shelter))
  const [formError, setFormError] = useState('')

  const parsedTotal = Number.parseInt(form.total_beds, 10)
  const parsedOccupied = Number.parseInt(form.occupied_beds, 10)
  const previewAvailable =
    form.operational_status === 'closed' || form.operational_status === 'full'
      ? 0
      : Number.isFinite(parsedTotal) && Number.isFinite(parsedOccupied)
        ? Math.max(0, parsedTotal - parsedOccupied)
        : 0

  const handleFieldChange = (field) => (event) => {
    const value = event.target.value
    setForm((prev) => {
      const next = { ...prev, [field]: value }
      if (field === 'occupied_beds' || field === 'total_beds') {
        const nextTotal = Number.parseInt(next.total_beds, 10)
        const nextOccupied = Number.parseInt(next.occupied_beds, 10)
        if (
          Number.isFinite(nextTotal) &&
          Number.isFinite(nextOccupied) &&
          next.operational_status !== 'closed'
        ) {
          if (nextTotal === 0 || nextOccupied >= nextTotal) {
            next.operational_status = 'full'
          } else if (prev.operational_status === 'full' && nextOccupied < nextTotal) {
            next.operational_status = 'open'
          }
        }
      }
      return next
    })
  }

  const handleFormSubmit = async (event) => {
    event.preventDefault()
    setFormError('')

    const name = form.name.trim()
    if (!name) {
      setFormError('Shelter name is required.')
      return
    }

    const latitude = Number(form.latitude)
    const longitude = Number(form.longitude)
    if (!Number.isFinite(latitude) || latitude < -90 || latitude > 90) {
      setFormError('Latitude must be a valid number between -90 and 90.')
      return
    }
    if (!Number.isFinite(longitude) || longitude < -180 || longitude > 180) {
      setFormError('Longitude must be a valid number between -180 and 180.')
      return
    }

    const totalBeds = Number.parseInt(form.total_beds, 10)
    const occupiedBeds = Number.parseInt(form.occupied_beds, 10)
    const foodUnits = Number.parseInt(form.food_units, 10)
    const waterLiters = Number.parseInt(form.water_liters, 10)
    const medicalKits = Number.parseInt(form.medical_kits, 10)

    if (
      !Number.isInteger(totalBeds) ||
      totalBeds < 0 ||
      !Number.isInteger(occupiedBeds) ||
      occupiedBeds < 0
    ) {
      setFormError('Bed counts must be non-negative whole numbers.')
      return
    }
    if (occupiedBeds > totalBeds) {
      setFormError('Occupied beds cannot exceed total beds.')
      return
    }
    if (
      !Number.isInteger(foodUnits) ||
      foodUnits < 0 ||
      !Number.isInteger(waterLiters) ||
      waterLiters < 0 ||
      !Number.isInteger(medicalKits) ||
      medicalKits < 0
    ) {
      setFormError('Resource quantities cannot be negative.')
      return
    }

    const facilities = form.facilitiesText
      .split(',')
      .map((item) => item.trim())
      .filter(Boolean)

    const payload = {
      name,
      sector: form.sector.trim(),
      latitude,
      longitude,
      total_beds: totalBeds,
      occupied_beds: occupiedBeds,
      facilities,
      operational_status: isAuthorizedCoordinator
        ? form.operational_status
        : isEditing
          ? shelter.operational_status
          : 'open',
      is_demo: true,
      resources: {
        food_units: foodUnits,
        water_liters: waterLiters,
        medical_kits: medicalKits,
      },
    }

    try {
      await onSubmit(payload)
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to save shelter.')
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="shelter-modal-title"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <div>
            <span className="demo-badge">SYNTHETIC DEMO ENTRY</span>
            <h3 id="shelter-modal-title">
              {isEditing ? `Edit Shelter: ${shelter.name}` : 'Register New Demo Shelter'}
            </h3>
          </div>
          <button type="button" className="modal-close-btn" onClick={onClose} aria-label="Close">
            ×
          </button>
        </div>

        <form className="shelter-form" onSubmit={handleFormSubmit} noValidate>
          {formError && (
            <div className="form-error-banner" role="alert">
              {formError}
            </div>
          )}

          <div className="form-grid">
            <label className="form-field form-field--wide">
              <span>Shelter Name *</span>
              <input
                type="text"
                value={form.name}
                onChange={handleFieldChange('name')}
                placeholder="e.g., Riverside Relief Annex (Demo)"
                required
              />
            </label>

            <label className="form-field form-field--wide">
              <span>Sector / District</span>
              <input
                type="text"
                value={form.sector}
                onChange={handleFieldChange('sector')}
                placeholder="e.g., Sector G — East Basin"
              />
            </label>

            <label className="form-field">
              <span>Latitude *</span>
              <input
                type="number"
                step="0.0001"
                value={form.latitude}
                onChange={handleFieldChange('latitude')}
                required
              />
            </label>

            <label className="form-field">
              <span>Longitude *</span>
              <input
                type="number"
                step="0.0001"
                value={form.longitude}
                onChange={handleFieldChange('longitude')}
                required
              />
            </label>

            <label className="form-field">
              <span>Total Beds *</span>
              <input
                type="number"
                min="0"
                step="1"
                value={form.total_beds}
                onChange={handleFieldChange('total_beds')}
                required
              />
            </label>

            <label className="form-field">
              <span>Occupied Beds *</span>
              <input
                type="number"
                min="0"
                step="1"
                value={form.occupied_beds}
                onChange={handleFieldChange('occupied_beds')}
                required
              />
            </label>

            <div className="form-field">
              <span>Available Beds (Calculated)</span>
              <div className="computed-preview">{previewAvailable} beds</div>
            </div>

            <label className="form-field">
              <span>Operational Status</span>
              <select
                value={form.operational_status}
                onChange={handleFieldChange('operational_status')}
                disabled={!isAuthorizedCoordinator}
              >
                <option value="open">Open</option>
                <option value="full">Full</option>
                <option value="closed">Closed</option>
              </select>
              {!isAuthorizedCoordinator && (
                <small className="field-hint">
                  Demo Coordinator role required to modify status.
                </small>
              )}
            </label>

            <label className="form-field form-field--wide">
              <span>Facilities (comma-separated)</span>
              <input
                type="text"
                value={form.facilitiesText}
                onChange={handleFieldChange('facilitiesText')}
                placeholder="Medical First Aid, Backup Generator, Potable Water"
              />
            </label>

            <div className="form-section-divider form-field--wide">
              <strong>Tracked Supply Quantities</strong>
            </div>

            <label className="form-field">
              <span>Food (units)</span>
              <input
                type="number"
                min="0"
                step="1"
                value={form.food_units}
                onChange={handleFieldChange('food_units')}
                required
              />
            </label>

            <label className="form-field">
              <span>Water (liters)</span>
              <input
                type="number"
                min="0"
                step="1"
                value={form.water_liters}
                onChange={handleFieldChange('water_liters')}
                required
              />
            </label>

            <label className="form-field">
              <span>Medical Kits</span>
              <input
                type="number"
                min="0"
                step="1"
                value={form.medical_kits}
                onChange={handleFieldChange('medical_kits')}
                required
              />
            </label>
          </div>

          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={onClose} disabled={isSaving}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={isSaving}>
              {isSaving
                ? 'Saving...'
                : isEditing
                  ? 'Save Changes'
                  : 'Register Shelter'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

export default ShelterFormModal
