function BackendStatusBadge({
  browserOnline,
  healthState,
  pendingQueueCount = 0,
  isSyncing = false,
  onRecheck,
  onOpenOfflinePanel,
}) {
  const isChecking = healthState.status === 'loading'
  const isBackendUp = healthState.status === 'connected'
  const isOnline = browserOnline && isBackendUp

  let connectivityLabel = 'ONLINE'
  let connectivityClass = 'conn-pill--online'
  if (!browserOnline) {
    connectivityLabel = 'OFFLINE · Browser Disconnected'
    connectivityClass = 'conn-pill--offline'
  } else if (healthState.status === 'error') {
    connectivityLabel = 'OFFLINE · Cached Mode'
    connectivityClass = 'conn-pill--offline'
  } else if (isChecking) {
    connectivityLabel = 'CHECKING CONNECTION...'
    connectivityClass = 'conn-pill--checking'
  }

  let backendDetail = 'Checking API...'
  if (isBackendUp && healthState.data) {
    backendDetail = `API ${healthState.data.status.toUpperCase()} · SQLite ${healthState.data.database}`
  } else if (!browserOnline) {
    backendDetail = 'Using IndexedDB Cache'
  } else if (healthState.status === 'error') {
    backendDetail = `Backend Unreachable (${healthState.error})`
  }

  return (
    <div className="api-status-wrap" aria-live="polite">
      <button
        type="button"
        className={`conn-pill ${connectivityClass}`}
        onClick={onOpenOfflinePanel}
        title={`${connectivityLabel} — ${backendDetail}`}
      >
        <span className="api-dot" aria-hidden="true" />
        <span>{connectivityLabel}</span>
      </button>

      {isOnline && (
        <span className="api-detail-text" title={backendDetail}>
          {backendDetail}
        </span>
      )}

      {(pendingQueueCount > 0 || isSyncing) && (
        <button
          type="button"
          className="queue-count-pill"
          onClick={onOpenOfflinePanel}
          title="View offline hazard sync queue"
        >
          {isSyncing ? 'Syncing...' : `${pendingQueueCount} Queued`}
        </button>
      )}

      <button
        type="button"
        className="api-recheck-btn"
        onClick={onRecheck}
        disabled={isChecking}
      >
        {isChecking ? 'Checking...' : 'Recheck'}
      </button>
    </div>
  )
}

export default BackendStatusBadge
