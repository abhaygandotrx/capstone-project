import { render } from '@testing-library/react'
import type { InternalAxiosRequestConfig } from 'axios'
import { MemoryRouter } from 'react-router-dom'
import { onTestFinished } from 'vitest'
import App from '@/App'
import { AuthProvider } from '@/contexts/AuthContext'
import { api } from '@/services/api'
import type { Me, Overview } from '@/types/api'

export const adminUser: Me = {
  id: '11111111-1111-1111-1111-111111111111',
  email: 'admin@example.com',
  full_name: 'Platform Admin',
  role: 'admin',
  is_active: true,
  last_login_at: null,
  created_at: '2026-11-01T00:00:00Z',
  permissions: ['dashboard:read', 'audit:read', 'users:manage'],
}

export const viewerUser: Me = { ...adminUser, role: 'viewer', email: 'viewer@example.com', permissions: ['dashboard:read'] }

const unavailable = { available: false, value: null, unit: '%', reason: 'Prometheus not configured', source: 'prometheus' }

export function makeOverview(partial: Partial<Overview> = {}): Overview {
  const days = Array.from({ length: 14 }, (_, i) => `2026-11-${String(14 + i).padStart(2, '0')}`)
  return {
    generated_at: new Date().toISOString(),
    applications_total: 0,
    active_deployments: 0,
    healthy_services: 0,
    unhealthy_services: 0,
    unknown_services: 0,
    open_incidents: 0,
    pipeline_success_rate: null,
    pipelines_finished_30d: 0,
    avg_deployment_duration_seconds: null,
    running_containers: { ...unavailable, unit: 'containers', source: 'kubernetes', reason: 'Kubernetes not connected' },
    cluster_health: { ...unavailable, source: 'kubernetes', reason: 'Kubernetes not connected' },
    cpu_utilization: unavailable,
    memory_utilization: unavailable,
    error_rate: unavailable,
    recent_deployments: [],
    recent_incidents: [],
    recent_activity: [],
    deployment_history: days.map((date) => ({ date, succeeded: 0, failed: 0, rolled_back: 0 })),
    incident_trend: days.map((date) => ({ date, critical: 0, high: 0, medium: 0, low: 0 })),
    ...partial,
  }
}

type Handler = (config: InternalAxiosRequestConfig) => { status: number; data: unknown }

/**
 * Route every axios request through `handler` instead of the network — exercises the real
 * api client (interceptors, auth headers) without a backend.
 */
export function mockApi(handler: Handler) {
  const calls: InternalAxiosRequestConfig[] = []
  const original = api.defaults.adapter
  onTestFinished(() => {
    api.defaults.adapter = original
  })
  api.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    calls.push(config)
    const { status, data } = handler(config)
    const response = { data, status, statusText: String(status), headers: {}, config }
    if (status >= 400) {
      const err = Object.assign(new Error(`HTTP ${status}`), { isAxiosError: true, response, config })
      throw err
    }
    return response
  }
  return calls
}

export function renderApp(path = '/') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  )
}
