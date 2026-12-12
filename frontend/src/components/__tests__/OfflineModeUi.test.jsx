import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import BackendStatusBadge from '../BackendStatusBadge'
import HazardReportModal from '../HazardReportModal'
import OfflineSyncPanel from '../OfflineSyncPanel'

afterEach(() => {
  cleanup()
})

describe('Phase 5 Offline UI Components', () => {
  it('renders clear Online and Offline connectivity indicators', () => {
    const { rerender } = render(
      <BackendStatusBadge
        browserOnline={true}
        healthState={{
          status: 'connected',
          data: { status: 'ok', database: 'connected' },
          error: null,
        }}
        pendingQueueCount={0}
        onRecheck={vi.fn()}
        onOpenOfflinePanel={vi.fn()}
      />
    )

    expect(screen.getByText('ONLINE')).toBeInTheDocument()

    rerender(
      <BackendStatusBadge
        browserOnline={false}
        healthState={{
          status: 'error',
          data: null,
          error: 'Browser is offline',
        }}
        pendingQueueCount={2}
        onRecheck={vi.fn()}
        onOpenOfflinePanel={vi.fn()}
      />
    )

    expect(screen.getByText('OFFLINE · Browser Disconnected')).toBeInTheDocument()
    expect(screen.getByText('2 Queued')).toBeInTheDocument()
  })

  it('displays cached warnings, queued/failed/synced states, and demo contacts when offline', () => {
    render(
      <OfflineSyncPanel
        isOnline={false}
        browserOnline={false}
        isUsingCachedData={true}
        cacheTimestamps={{ latestCachedAt: '2026-12-12T10:30:00Z' }}
        sheltersCount={6}
        shelterResourcesCount={6}
        hazardsCount={8}
        roadSegmentsCount={22}
        contacts={[
          {
            id: 1,
            agency_name: 'Regional Flood Coordination Desk (Demo)',
            role: 'Flood Routing',
            phone: '+1-555-0101',
            channel: 'Demo VHF Ch. 16',
            availability: '24/7 (Synthetic Demo)',
            is_demo: true,
          },
        ]}
        contactsLoading={false}
        contactsError=""
        queuedReports={[
          {
            localId: 'q-1',
            status: 'queued',
            createdAt: '2026-12-12T10:35:00Z',
            payload: {
              title: 'Queued Road Report',
              hazard_type: 'flooded_road',
              severity: 'high',
              latitude: 28.63,
              longitude: 77.22,
              description: 'Waiting for connection.',
              reporter_name: 'Anonymous',
            },
          },
          {
            localId: 'q-2',
            status: 'failed',
            retryCount: 1,
            lastError: 'Network error',
            createdAt: '2026-12-12T10:36:00Z',
            payload: {
              title: 'Failed Bridge Report',
              hazard_type: 'blocked_bridge',
              severity: 'critical',
              latitude: 28.62,
              longitude: 77.24,
              description: 'Retry test.',
              reporter_name: 'Citizen-2',
            },
          },
        ]}
        queueLoading={false}
        isSyncing={false}
        syncNotice=""
        syncError=""
        onSyncNow={vi.fn()}
        onRetryItem={vi.fn()}
        onRemoveQueueItem={vi.fn()}
        onClearSynchronized={vi.fn()}
        onOpenReportModal={vi.fn()}
        onRefreshAll={vi.fn()}
      />
    )

    expect(screen.getByText(/Offline Mode Active/i)).toBeInTheDocument()
    expect(screen.getByText(/Server-side verification and synchronization have/i)).toBeInTheDocument()
    expect(screen.getByText('QUEUED')).toBeInTheDocument()
    expect(screen.getByText('FAILED')).toBeInTheDocument()
    expect(screen.getByText('Regional Flood Coordination Desk (Demo)')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Sync Now \(2\)/i })).toBeDisabled()
  })

  it('switches Citizen Hazard Report modal to offline queue mode when offline', () => {
    render(
      <HazardReportModal
        draftForm={{
          title: '',
          hazard_type: 'flooded_road',
          severity: 'medium',
          latitude: '28.628',
          longitude: '77.224',
          description: '',
          reporter_name: '',
          road_segment_id: '',
        }}
        onChangeDraftForm={vi.fn()}
        roadSegments={[]}
        isOnline={false}
        isSaving={false}
        onStartPickOnMap={vi.fn()}
        onClose={vi.fn()}
        onSubmit={vi.fn()}
      />
    )

    expect(screen.getByText(/will not be verified automatically/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Save Offline to Queue/i })).toBeInTheDocument()
  })
})
