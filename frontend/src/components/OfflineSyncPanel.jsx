import { DEMO_DATA_DISCLAIMER } from '../data/demoOperationsData'
import { HAZARD_TYPE_META } from '../utils/mapIcons'

function formatTimestamp(isoString) {
  if (!isoString) return 'Not cached yet'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleString()
}

const QUEUE_STATUS_BADGES = {
  queued: { label: 'QUEUED', className: 'queue-status--queued' },
  syncing: { label: 'SYNCING', className: 'queue-status--syncing' },
  synchronized: { label: 'SYNCHRONIZED', className: 'queue-status--synced' },
  failed: { label: 'FAILED', className: 'queue-status--failed' },
}

function OfflineSyncPanel({
  isOnline,
  browserOnline,
  isUsingCachedData,
  cacheTimestamps,
  sheltersCount,
  shelterResourcesCount,
  hazardsCount,
  roadSegmentsCount,
  contacts,
  contactsLoading,
  contactsError,
  queuedReports,
  queueLoading,
  isSyncing,
  syncNotice,
  syncError,
  onSyncNow,
  onRetryItem,
  onRemoveQueueItem,
  onClearSynchronized,
  onOpenReportModal,
  onRefreshAll,
}) {
  const pendingOrFailedCount = queuedReports.filter(
    (item) => item.status === 'queued' || item.status === 'failed'
  ).length
  const syncedCount = queuedReports.filter((item) => item.status === 'synchronized').length

  return (
    <section className="shelter-manager-page" aria-label="Offline mode, sync queue, and emergency contacts">
      <div className="manager-header-bar">
        <div>
          <div className="manager-title-row">
            <h2>Offline Cache, Sync Queue &amp; Emergency Contacts</h2>
            <span className="demo-badge">SYNTHETIC DEMO DATA</span>
          </div>
          <p className="manager-subtitle">{DEMO_DATA_DISCLAIMER}</p>
        </div>

        <div className="manager-header-actions">
          <button
            type="button"
            className="btn-secondary"
            onClick={onRefreshAll}
            disabled={!isOnline || isSyncing}
          >
            Refresh Server Cache
          </button>
          <button type="button" className="btn-primary" onClick={onOpenReportModal}>
            + Report Hazard
          </button>
        </div>
      </div>

      {!isOnline ? (
        <div className="offline-warning-banner" role="alert">
          <strong>
            Offline Mode Active ({!browserOnline ? 'Browser Offline' : 'Backend Unreachable'}):
          </strong>{' '}
          Displaying locally cached IndexedDB data from{' '}
          <strong>{formatTimestamp(cacheTimestamps?.latestCachedAt)}</strong>. Displayed
          shelter beds, hazard statuses, and routes may be outdated. Server-side verification and
          synchronization have <strong>not</strong> occurred.
        </div>
      ) : isUsingCachedData ? (
        <div className="role-notice" role="status">
          Serving cached data while refreshing from server.
        </div>
      ) : (
        <div className="form-success-banner" role="status">
          <span>
            Online &amp; Connected — Local IndexedDB cache refreshed at{' '}
            <strong>{formatTimestamp(cacheTimestamps?.latestCachedAt)}</strong>.
          </span>
        </div>
      )}

      <div className="offline-cache-grid">
        <article className="manager-kpi">
          <span>Shelters Cached</span>
          <strong>{sheltersCount}</strong>
          <small className="cache-meta">{formatTimestamp(cacheTimestamps?.shelters)}</small>
        </article>
        <article className="manager-kpi">
          <span>Resource Inventories</span>
          <strong>{shelterResourcesCount}</strong>
          <small className="cache-meta">
            {formatTimestamp(cacheTimestamps?.shelterResources)}
          </small>
        </article>
        <article className="manager-kpi">
          <span>Hazards Cached</span>
          <strong>{hazardsCount}</strong>
          <small className="cache-meta">{formatTimestamp(cacheTimestamps?.hazards)}</small>
        </article>
        <article className="manager-kpi">
          <span>Road Segments</span>
          <strong>{roadSegmentsCount}</strong>
          <small className="cache-meta">{formatTimestamp(cacheTimestamps?.roadNetwork)}</small>
        </article>
        <article className="manager-kpi">
          <span>Emergency Contacts</span>
          <strong>{contacts.length}</strong>
          <small className="cache-meta">{formatTimestamp(cacheTimestamps?.contacts)}</small>
        </article>
      </div>

      <section className="offline-section-card" aria-label="Offline hazard report queue">
        <div className="section-heading-row">
          <div>
            <h3>Offline Citizen Hazard-Report Queue</h3>
            <p className="manager-subtitle">
              Queued reports are stored in IndexedDB and synced automatically as{' '}
              <strong>Pending (unverified)</strong> when connectivity returns. Offline submissions
              are never auto-verified.
            </p>
          </div>
          <div className="card-actions">
            <button
              type="button"
              className="btn-primary btn-sm"
              onClick={onSyncNow}
              disabled={!isOnline || isSyncing || pendingOrFailedCount === 0}
            >
              {isSyncing ? 'Syncing...' : `Sync Now (${pendingOrFailedCount})`}
            </button>
            {syncedCount > 0 && (
              <button
                type="button"
                className="btn-secondary btn-sm"
                onClick={onClearSynchronized}
                disabled={isSyncing}
              >
                Clear Synchronized ({syncedCount})
              </button>
            )}
          </div>
        </div>

        {syncNotice && (
          <div className="form-success-banner" role="status">
            <span>{syncNotice}</span>
          </div>
        )}
        {syncError && (
          <div className="form-error-banner" role="alert">
            {syncError}
          </div>
        )}

        {queueLoading ? (
          <div className="empty-state">Loading offline report queue from IndexedDB...</div>
        ) : queuedReports.length === 0 ? (
          <div className="empty-state">
            No offline citizen hazard reports in the queue. Submit a report while offline (or
            after disconnecting the backend) to test IndexedDB queueing and auto-sync.
          </div>
        ) : (
          <div className="shelter-cards-grid">
            {queuedReports.map((item) => {
              const badge = QUEUE_STATUS_BADGES[item.status] || QUEUE_STATUS_BADGES.queued
              const typeMeta = HAZARD_TYPE_META[item.payload?.hazard_type] || {
                label: item.payload?.hazard_type,
              }
              return (
                <article key={item.localId} className="shelter-card">
                  <div className="shelter-card-top">
                    <div>
                      <div className="shelter-card-badges">
                        <span className={`queue-status-pill ${badge.className}`}>
                          {badge.label}
                        </span>
                        <span className="demo-tag-pill">
                          {(item.payload?.severity || 'medium').toUpperCase()}
                        </span>
                      </div>
                      <h3>{item.payload?.title || `${typeMeta.label} Report`}</h3>
                      <p className="shelter-sector">
                        {typeMeta.label} · Reporter: {item.payload?.reporter_name || 'Anonymous'}
                      </p>
                    </div>
                    <span className="popup-coords">
                      {Number(item.payload?.latitude).toFixed(4)},{' '}
                      {Number(item.payload?.longitude).toFixed(4)}
                    </span>
                  </div>

                  <p className="hazard-card-desc">{item.payload?.description}</p>

                  {item.status === 'synchronized' && (
                    <div className="verification-meta-box">
                      <div>
                        <strong>Server Hazard ID:</strong> #{item.serverHazardId ?? '—'} (Status:{' '}
                        <strong>{(item.serverStatus || 'pending').toUpperCase()}</strong>)
                      </div>
                      <div>
                        <strong>Synced at:</strong> {formatTimestamp(item.syncedAt)}
                      </div>
                    </div>
                  )}

                  {item.status === 'failed' && item.lastError && (
                    <div className="form-error-banner" role="alert">
                      <strong>Sync failed (attempt {item.retryCount}):</strong> {item.lastError}
                    </div>
                  )}

                  <div className="shelter-card-footer">
                    <span className="updated-meta">
                      Queued: {formatTimestamp(item.createdAt)}
                    </span>
                    <div className="card-actions">
                      {item.status === 'failed' && (
                        <button
                          type="button"
                          className="btn-primary btn-sm"
                          disabled={!isOnline || isSyncing}
                          onClick={onRetryItem}
                        >
                          Retry Sync
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn-secondary btn-sm"
                        disabled={item.status === 'syncing'}
                        onClick={() => onRemoveQueueItem(item.localId)}
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                </article>
              )
            })}
          </div>
        )}
      </section>

      <section className="offline-section-card" aria-label="Emergency coordination contacts">
        <div className="section-heading-row">
          <div>
            <h3>Emergency Coordination Contacts</h3>
            <p className="manager-subtitle">
              Cached in IndexedDB for offline access. All numbers below are fictional synthetic
              demo contacts.
            </p>
          </div>
          {!isOnline && <span className="demo-tag-pill">Cached Offline Copy</span>}
        </div>

        {contactsError && (
          <div className="form-error-banner" role="alert">
            {contactsError}
          </div>
        )}

        {contactsLoading && contacts.length === 0 ? (
          <div className="empty-state">Loading emergency contacts...</div>
        ) : contacts.length === 0 ? (
          <div className="empty-state">
            No cached emergency contacts available. Connect online once to populate the local
            IndexedDB cache.
          </div>
        ) : (
          <div className="contacts-grid">
            {contacts.map((contact) => (
              <article key={contact.id} className="contact-card">
                <div className="shelter-card-badges">
                  <span className="demo-tag-pill">Synthetic Demo Contact</span>
                  <span className="status-time">{contact.availability}</span>
                </div>
                <h4>{contact.agency_name}</h4>
                <p className="shelter-sector">{contact.role}</p>
                <div className="contact-details">
                  <span>
                    <strong>Phone:</strong> {contact.phone}
                  </span>
                  <span>
                    <strong>Channel:</strong> {contact.channel}
                  </span>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </section>
  )
}

export default OfflineSyncPanel
