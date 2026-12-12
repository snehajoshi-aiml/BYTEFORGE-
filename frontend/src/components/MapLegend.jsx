import {
  HAZARD_SEVERITY_STYLES,
  HAZARD_TYPE_META,
  SHELTER_STYLES,
} from '../utils/mapIcons'
import MarkerGlyph from './MarkerGlyph'

function MapLegend() {
  return (
    <section className="panel-section legend-section" aria-label="Map marker legend">
      <div className="section-heading-row">
        <h3>Map Legend</h3>
        <span className="section-caption">Symbols &amp; Routes</span>
      </div>

      <div className="legend-group">
        <p className="legend-group-title">Relief Shelters (Circle Pin + Bed Count)</p>
        <ul className="legend-list">
          {Object.entries(SHELTER_STYLES).map(([key, item]) => (
            <li key={key} className="legend-item">
              <span
                className="legend-swatch legend-swatch--circle"
                style={{ '--swatch-color': item.color }}
              >
                <MarkerGlyph kind="shelter" size={14} />
              </span>
              <span className="legend-text">
                <strong>{item.label}</strong>
                <span>{item.description}</span>
              </span>
            </li>
          ))}
        </ul>
      </div>

      <div className="legend-group">
        <p className="legend-group-title">Hazard Types (Square/Diamond Pin)</p>
        <ul className="legend-list">
          {Object.entries(HAZARD_TYPE_META).map(([typeKey, meta]) => (
            <li key={typeKey} className="legend-item">
              <span
                className="legend-swatch legend-swatch--diamond"
                style={{ '--swatch-color': '#334155' }}
              >
                <MarkerGlyph kind={typeKey} size={14} />
              </span>
              <span className="legend-text">
                <strong>{meta.label}</strong>
              </span>
            </li>
          ))}
        </ul>
      </div>

      <div className="legend-group">
        <p className="legend-group-title">Hazard Severity &amp; Verification</p>
        <ul className="legend-list legend-list--compact">
          {Object.entries(HAZARD_SEVERITY_STYLES).map(([severityKey, style]) => (
            <li key={severityKey} className="legend-severity-row">
              <span
                className="severity-dot"
                style={{ backgroundColor: style.color }}
                aria-hidden="true"
              />
              <span className="legend-text">
                <strong>{style.label}</strong>
                <span>{style.description}</span>
              </span>
            </li>
          ))}
        </ul>
        <p className="legend-footnote">
          <span className="verified-chip-inline">✓</span> Verified active (affects routing).{' '}
          <span className="pending-chip-inline">?</span> Pending unverified (dashed border; never
          treated as confirmed). Faded pins indicate cleared/rejected reports.
        </p>
      </div>

      <div className="legend-group">
        <p className="legend-group-title">Route &amp; Synthetic Road Network</p>
        <ul className="legend-list legend-list--compact">
          <li className="legend-severity-row">
            <span className="legend-line legend-line--route" aria-hidden="true" />
            <span className="legend-text">
              <strong>Calculated Safe Route</strong>
              <span>Optimal open-shelter path</span>
            </span>
          </li>
          <li className="legend-severity-row">
            <span className="legend-line legend-line--blocked" aria-hidden="true" />
            <span className="legend-text">
              <strong>Blocked Road Segment</strong>
              <span>Closed by verified hazard</span>
            </span>
          </li>
          <li className="legend-severity-row">
            <span className="legend-line legend-line--road" aria-hidden="true" />
            <span className="legend-text">
              <strong>Passable Demo Road</strong>
              <span>Synthetic network edge</span>
            </span>
          </li>
        </ul>
      </div>
    </section>
  )
}

export default MapLegend
