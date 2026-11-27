import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { tokenStore } from '@/services/api'
import type { Me, Overview } from '@/types/api'
import { adminUser, makeOverview, mockApi, renderApp, viewerUser } from './helpers'

function signedIn(user: Me, overview: Overview | { status: number; data: unknown }) {
  tokenStore.set({ access_token: 'a', refresh_token: 'r', token_type: 'bearer', expires_in: 1800 })
  return mockApi((config) => {
    if (config.url === '/auth/me') return { status: 200, data: user }
    if (config.url === '/dashboard/overview') return 'status' in overview && 'data' in overview
      ? (overview as { status: number; data: unknown })
      : { status: 200, data: overview }
    if (config.url === '/notifications/unread-count') return { status: 200, data: { count: 3 } }
    if (config.url === '/integrations')
      return {
        status: 200,
        data: [
          { name: 'postgresql', state: 'connected', detail: 'OK', url: null, latency_ms: 1.2, checked_at: '' },
          { name: 'jenkins', state: 'not_configured', detail: 'URL not set', url: null, latency_ms: null, checked_at: '' },
        ],
      }
    return { status: 404, data: {} }
  })
}

describe('overview dashboard', () => {
  it('renders real KPI values from the API', async () => {
    signedIn(
      adminUser,
      makeOverview({
        applications_total: 4,
        healthy_services: 3,
        unhealthy_services: 1,
        pipeline_success_rate: 87.5,
        pipelines_finished_30d: 8,
        avg_deployment_duration_seconds: 95,
        recent_incidents: [
          {
            id: 'i1',
            title: 'High error rate on payments',
            severity: 'high',
            status: 'investigating',
            affected_service: 'payments',
            detected_at: new Date().toISOString(),
          },
        ],
      }),
    )
    renderApp('/')
    expect(await screen.findByText('87.5%')).toBeInTheDocument()
    expect(screen.getByText('1m 35s')).toBeInTheDocument()
    expect(screen.getByText('High error rate on payments')).toBeInTheDocument()
    expect(screen.getByText('Investigating')).toBeInTheDocument()
    expect(screen.getByLabelText('Notifications (3 unread)')).toBeInTheDocument()
  })

  it('labels unavailable infrastructure metrics instead of inventing numbers', async () => {
    signedIn(adminUser, makeOverview())
    renderApp('/')
    await screen.findAllByText('Not connected')
    const cpu = screen.getByText('CPU utilization').closest('.card') as HTMLElement
    expect(within(cpu).getByText('Not connected')).toBeInTheDocument()
    expect(within(cpu).getByText('Prometheus not configured')).toBeInTheDocument()
    expect(screen.getAllByText('Not connected')).toHaveLength(5)
    expect(screen.getByText('No deployments in the last 14 days')).toBeInTheDocument()
  })

  it('shows an error state with retry when the API fails', async () => {
    signedIn(adminUser, { status: 500, data: { detail: 'Internal server error' } })
    renderApp('/')
    expect(await screen.findByText('Couldn’t load this data')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument()
  })

  it('offers a table view for charts', async () => {
    const overview = makeOverview()
    overview.deployment_history[13] = { date: overview.deployment_history[13]!.date, succeeded: 4, failed: 1, rolled_back: 0 }
    signedIn(adminUser, overview)
    renderApp('/')
    const user = userEvent.setup()
    await user.click((await screen.findAllByRole('button', { name: /table/i }))[0]!)
    const table = screen.getByRole('table')
    expect(within(table).getByText('Succeeded')).toBeInTheDocument()
    expect(within(table).getByText('4')).toBeInTheDocument()
  })
})

describe('navigation and RBAC', () => {
  it('hides admin-only navigation from viewers', async () => {
    signedIn(viewerUser, makeOverview())
    renderApp('/')
    await screen.findByRole('heading', { name: 'Overview' })
    const nav = screen.getAllByRole('navigation', { name: 'Main' })[0]!
    expect(within(nav).queryByText('Audit Log')).not.toBeInTheDocument()
    expect(within(nav).getByText('Incidents')).toBeInTheDocument()
  })

  it('redirects viewers away from the audit log route', async () => {
    signedIn(viewerUser, makeOverview())
    renderApp('/audit')
    expect(await screen.findByRole('heading', { name: 'Overview' })).toBeInTheDocument()
  })

  it('shows an honest "not built yet" page for future modules', async () => {
    signedIn(adminUser, makeOverview())
    renderApp('/')
    const user = userEvent.setup()
    await screen.findByRole('heading', { name: 'Overview' })
    const nav = screen.getAllByRole('navigation', { name: 'Main' })[0]!
    await user.click(within(nav).getByText('Pipelines'))
    expect(await screen.findByText('Delivered in Phase 3')).toBeInTheDocument()
    expect(screen.getByText(/No placeholder data is shown here/)).toBeInTheDocument()
  })

  it('shows live integration status in settings', async () => {
    signedIn(adminUser, makeOverview())
    renderApp('/settings?tab=integrations')
    expect(await screen.findByText('PostgreSQL')).toBeInTheDocument()
    expect(screen.getByText('Connected')).toBeInTheDocument()
    expect(screen.getByText('Not configured')).toBeInTheDocument()
  })
})
