import L from 'leaflet'

export const SHELTER_STYLES = {
  open: {
    label: 'Open Shelter',
    description: 'Beds available (>20%)',
    color: '#059669',
    ring: '#d1fae5',
  },
  limited: {
    label: 'Limited Capacity',
    description: 'Open, <=20% beds left',
    color: '#0284c7',
    ring: '#e0f2fe',
  },
  full: {
    label: 'Full Shelter',
    description: '0 beds / intake full',
    color: '#475569',
    ring: '#e2e8f0',
  },
  closed: {
    label: 'Closed Shelter',
    description: 'Offline / intake halted',
    color: '#64748b',
    ring: '#f1f5f9',
  },
}

export function getShelterVisualKey(shelter) {
  if (shelter.operational_status === 'closed') return 'closed'
  if (shelter.operational_status === 'full' || shelter.available_beds <= 0) return 'full'
  if (shelter.total_beds > 0 && shelter.available_beds / shelter.total_beds <= 0.2) {
    return 'limited'
  }
  return 'open'
}

export const HAZARD_TYPE_META = {
  flooded_road: {
    label: 'Flooded Road',
    shortLabel: 'Flooded',
  },
  waterlogged_street: {
    label: 'Waterlogged Street',
    shortLabel: 'Waterlogged',
  },
  blocked_bridge: {
    label: 'Blocked Bridge',
    shortLabel: 'Bridge',
  },
  power_line: {
    label: 'Downed Power Line',
    shortLabel: 'Power Line',
  },
  damaged_road: {
    label: 'Damaged Road',
    shortLabel: 'Damaged',
  },
  other_obstruction: {
    label: 'Emergency Obstruction',
    shortLabel: 'Obstruction',
  },
}

export const HAZARD_SEVERITY_STYLES = {
  critical: {
    label: 'Critical Severity',
    description: 'Severe life-safety or total corridor blockage',
    color: '#991b1b',
    ring: '#fee2e2',
  },
  high: {
    label: 'High Severity',
    description: 'Impassable hazard / major disruption',
    color: '#dc2626',
    ring: '#fee2e2',
  },
  medium: {
    label: 'Medium Severity',
    description: 'Significant obstruction or detour needed',
    color: '#d97706',
    ring: '#fef3c7',
  },
  low: {
    label: 'Low Severity',
    description: 'Minor hazard / caution advised',
    color: '#ca8a04',
    ring: '#fef9c3',
  },
}

export const HAZARD_STATUS_META = {
  pending: {
    label: 'Pending (Unverified)',
    color: '#b45309',
    ring: '#fef3c7',
    badge: '?',
  },
  verified: {
    label: 'Verified (Active)',
    color: '#15803d',
    ring: '#dcfce7',
    badge: '✓',
  },
  rejected: {
    label: 'Rejected',
    color: '#475569',
    ring: '#e2e8f0',
    badge: '×',
  },
  cleared: {
    label: 'Cleared',
    color: '#0369a1',
    ring: '#e0f2fe',
    badge: '–',
  },
}

/**
 * Raw SVG inner elements (24x24 viewBox) used inside Leaflet divIcon HTML.
 */
export const MARKER_ICON_PATHS = {
  shelter: `
    <path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1v-9.5z" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>
    <path d="M12 7.5v5M9.5 10h5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
  `,
  flooded_road: `
    <path d="M3 15c1.5-1.5 3-1.5 4.5 0s3 1.5 4.5 0 3-1.5 4.5 0 3 1.5 4.5 0" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" fill="none"/>
    <path d="M3 19c1.5-1.5 3-1.5 4.5 0s3 1.5 4.5 0 3-1.5 4.5 0 3 1.5 4.5 0" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" fill="none"/>
    <path d="M12 4l4 6a4 4 0 1 1-8 0l4-6z" fill="currentColor" fill-opacity="0.22" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>
  `,
  blocked_bridge: `
    <path d="M3 14h18" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>
    <path d="M5 14v5M19 14v5M8 14a4 4 0 0 1 8 0" stroke="currentColor" stroke-width="2" stroke-linecap="round" fill="none"/>
    <path d="M9 5l6 6M15 5l-6 6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>
  `,
  power_line: `
    <path d="M13.5 2L6 13h5.5L10.5 22 18 11h-5.5L13.5 2z" fill="currentColor" fill-opacity="0.22" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/>
  `,
  waterlogged_street: `
    <path d="M3 16c1.5-1.2 3-1.2 4.5 0s3 1.2 4.5 0 3-1.2 4.5 0 3 1.2 4.5 0" stroke="currentColor" stroke-width="2" stroke-linecap="round" fill="none"/>
    <path d="M6 11h12M8 7h8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
  `,
  damaged_road: `
    <path d="M5 20L9 4M19 20L15 4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
    <path d="M12 6l-2 4 3 3-2 5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
  `,
  other_obstruction: `
    <path d="M12 3L2 20h20L12 3z" fill="currentColor" fill-opacity="0.2" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>
    <path d="M12 9v5M12 17h.01" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>
  `,
}

function buildMarkerHtml({
  iconKey,
  color,
  badgeText,
  shape,
  isSelected,
  muted,
  isPending,
}) {
  const iconSvg = MARKER_ICON_PATHS[iconKey] || MARKER_ICON_PATHS.shelter
  const selectedClass = isSelected ? ' bf-marker--selected' : ''
  const mutedClass = muted ? ' bf-marker--muted' : ''
  const pendingClass = isPending ? ' bf-marker--pending' : ''
  const shapeClass = shape === 'diamond' ? ' bf-marker--hazard' : ' bf-marker--shelter'

  return `
    <div class="bf-marker${shapeClass}${selectedClass}${mutedClass}${pendingClass}" style="--marker-color: ${color};">
      <div class="bf-marker-pin">
        <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
          ${iconSvg}
        </svg>
      </div>
      ${badgeText ? `<span class="bf-marker-badge">${badgeText}</span>` : ''}
    </div>
  `
}

export function createShelterDivIcon(shelter, isSelected = false) {
  const visualKey = getShelterVisualKey(shelter)
  const style = SHELTER_STYLES[visualKey] || SHELTER_STYLES.open
  const isClosed = shelter.operational_status === 'closed'
  const badgeText = isClosed ? 'X' : `${shelter.available_beds}`

  return L.divIcon({
    className: 'bf-div-icon',
    html: buildMarkerHtml({
      iconKey: 'shelter',
      color: style.color,
      badgeText,
      shape: 'circle',
      isSelected,
      muted: isClosed,
      isPending: false,
    }),
    iconSize: [38, 42],
    iconAnchor: [19, 36],
    popupAnchor: [0, -34],
  })
}

export function createHazardDivIcon(hazard, isSelected = false) {
  const severityStyle = HAZARD_SEVERITY_STYLES[hazard.severity] || HAZARD_SEVERITY_STYLES.medium
  const statusMeta = HAZARD_STATUS_META[hazard.status] || HAZARD_STATUS_META.pending
  const isPending = hazard.status === 'pending'
  const isMuted = hazard.status === 'cleared' || hazard.status === 'rejected'

  return L.divIcon({
    className: 'bf-div-icon',
    html: buildMarkerHtml({
      iconKey: hazard.hazard_type,
      color: severityStyle.color,
      badgeText: statusMeta.badge,
      shape: 'diamond',
      isSelected,
      muted: isMuted,
      isPending,
    }),
    iconSize: [36, 38],
    iconAnchor: [18, 32],
    popupAnchor: [0, -30],
  })
}

export function createLocationPickerIcon() {
  return L.divIcon({
    className: 'bf-div-icon',
    html: `
      <div class="bf-picker-pin" aria-hidden="true">
        <span class="bf-picker-dot"></span>
      </div>
    `,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  })
}

export function createRouteStartIcon() {
  return L.divIcon({
    className: 'bf-div-icon',
    html: `
      <div class="bf-start-pin" aria-hidden="true">
        <span>START</span>
      </div>
    `,
    iconSize: [52, 26],
    iconAnchor: [26, 13],
  })
}
