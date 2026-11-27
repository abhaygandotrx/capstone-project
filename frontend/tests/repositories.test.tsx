import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { tokenStore } from '@/services/api'
import type { Application, Me, Repository } from '@/types/api'
import { adminUser, mockApi, renderApp, viewerUser } from './helpers'

const developer = { ...adminUser, role: 'developer' as const, permissions: ['applications:read', 'applications:write', 'repositories:write'] }

const repo: Repository = {
  id: 'r1', provider: 'github', owner: 'acme', name: 'shop', full_name: 'acme/shop', html_url: 'https://github.com/acme/shop',
  default_branch: 'main', is_private: false, has_token: false, last_commit_sha: 'a'.repeat(40), last_synced_at: null,
  description: 'Demo shop', language: 'Python', stars: 7, pushed_at: null, applications_count: 0, created_at: new Date().toISOString(),
  webhook: { payload_url: 'http://localhost:8000/api/v1/webhooks/github', content_type: 'application/json', events: ['push'],
    registered_on_github: false, active: false, last_delivery_at: null, last_event: null, last_status: null },
}

const app: Application = {
  id: 'a1', name: 'shop', display_name: 'Shop', description: '', branch: 'main',
  build_config: { language: 'python', jenkins_job: 'autoops-pipeline', dockerfile: 'Dockerfile', context: '.', image_repository: null,
    trigger_on_push: true, fail_on_critical_vulnerabilities: true },
  health_status: 'unknown', health_checked_at: null,
  repository: { id: 'r1', full_name: 'acme/shop', html_url: '', default_branch: 'main', is_private: false },
  environments: [{ id: 'e1', name: 'dev', tier: 'development', namespace: 'shop-dev', strategy: 'rolling', replicas: 2,
    auto_deploy: true, requires_approval: false, health_check_path: '/health', created_at: '' }],
  latest_pipeline: { id: 'p1', status: 'error', commit_sha: 'abcdef1234', created_at: new Date().toISOString() },
  created_at: '', updated_at: '',
}

function signIn(user: Me = developer) {
  tokenStore.set({ access_token: 'a', refresh_token: 'r', token_type: 'bearer', expires_in: 1800 })
  return user
}

describe('repositories', () => {
  it('connects a repository and shows the webhook secret exactly once', async () => {
    const user = signIn()
    const repos: Repository[] = []
    const calls = mockApi((c) => {
      if (c.url === '/auth/me') return { status: 200, data: user }
      if (c.url === '/repositories' && c.method === 'get') return { status: 200, data: repos }
      if (c.url === '/repositories' && c.method === 'post') {
        repos.push(repo)
        return { status: 201, data: { ...repo, webhook_secret: 'f'.repeat(64) } }
      }
      return { status: 200, data: { count: 0 } }
    })
    renderApp('/repositories')
    const ui = userEvent.setup()
    await ui.click((await screen.findAllByRole('button', { name: /connect repository/i }))[0]!)
    const dialog = screen.getByRole('dialog')
    await ui.type(within(dialog).getByLabelText('Repository'), 'acme/shop')
    await ui.type(within(dialog).getByLabelText(/access token/i), 'github_pat_secret')
    await ui.click(within(dialog).getByRole('button', { name: 'Connect' }))

    const secretDialog = await screen.findByRole('dialog', { name: /acme\/shop connected/ })
    expect(within(secretDialog).getByText('f'.repeat(64))).toBeInTheDocument()
    expect(within(secretDialog).getByText(/will not be shown/)).toBeInTheDocument()
    const post = calls.find((c) => c.method === 'post' && c.url === '/repositories')!
    expect(JSON.parse(post.data as string)).toEqual({ repository: 'acme/shop', access_token: 'github_pat_secret' })
  })

  it('surfaces GitHub errors from the API', async () => {
    const user = signIn()
    mockApi((c) => {
      if (c.url === '/auth/me') return { status: 200, data: user }
      if (c.url === '/repositories' && c.method === 'post')
        return { status: 404, data: { detail: 'Repository or branch not found (private repositories need an access token)' } }
      if (c.url === '/repositories') return { status: 200, data: [] }
      return { status: 200, data: { count: 0 } }
    })
    renderApp('/repositories')
    const ui = userEvent.setup()
    await ui.click((await screen.findAllByRole('button', { name: /connect repository/i }))[0]!)
    const dialog = screen.getByRole('dialog')
    await ui.type(within(dialog).getByLabelText('Repository'), 'acme/private')
    await ui.click(within(dialog).getByRole('button', { name: 'Connect' }))
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('private repositories need an access token')
  })

  it('hides write actions from viewers', async () => {
    const user = signIn({ ...viewerUser, permissions: ['applications:read', 'dashboard:read'] })
    mockApi((c) => {
      if (c.url === '/auth/me') return { status: 200, data: user }
      if (c.url === '/repositories') return { status: 200, data: [repo] }
      return { status: 200, data: { count: 0 } }
    })
    renderApp('/repositories')
    expect(await screen.findByText('acme/shop')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /connect repository/i })).not.toBeInTheDocument()
    expect(screen.getByText('Awaiting first delivery')).toBeInTheDocument()
  })
})

describe('applications', () => {
  it('lists applications with pipeline status and an honest "Not run" label', async () => {
    const user = signIn()
    mockApi((c) => {
      if (c.url === '/auth/me') return { status: 200, data: user }
      if (c.url === '/applications') return { status: 200, data: { items: [app], total: 1, page: 1, size: 100 } }
      return { status: 200, data: { count: 0 } }
    })
    renderApp('/applications')
    expect(await screen.findByText('Shop')).toBeInTheDocument()
    expect(screen.getByText('acme/shop')).toBeInTheDocument()
    expect(screen.getByText('Not run')).toBeInTheDocument()
  })

  it('registers an application with dev + prod environments', async () => {
    const user = signIn()
    const calls = mockApi((c) => {
      if (c.url === '/auth/me') return { status: 200, data: user }
      if (c.url === '/applications' && c.method === 'get') return { status: 200, data: { items: [], total: 0, page: 1, size: 100 } }
      if (c.url === '/applications' && c.method === 'post') return { status: 201, data: app }
      if (c.url === '/repositories') return { status: 200, data: [repo] }
      if (c.url === '/repositories/r1/branches') return { status: 200, data: [{ name: 'main', sha: 'a', protected: true }] }
      if (c.url === '/applications/a1') return { status: 200, data: app }
      if (c.url?.startsWith('/repositories/r1/commits')) return { status: 200, data: [] }
      return { status: 200, data: { count: 0 } }
    })
    renderApp('/applications')
    const ui = userEvent.setup()
    await ui.click((await screen.findAllByRole('button', { name: /register application/i }))[0]!)
    const dialog = screen.getByRole('dialog')
    await ui.type(within(dialog).getByLabelText('Name (slug)'), 'Shop')
    await ui.selectOptions(within(dialog).getByLabelText('Repository'), 'r1')
    await ui.selectOptions(within(dialog).getByLabelText('Production strategy'), 'canary')
    await ui.click(within(dialog).getByRole('button', { name: 'Register' }))

    expect(await screen.findByRole('heading', { name: 'Shop' })).toBeInTheDocument()
    const body = JSON.parse(calls.find((c) => c.method === 'post' && c.url === '/applications')!.data as string)
    expect(body.name).toBe('shop') // lower-cased slug
    expect(body.repository_id).toBe('r1')
    expect(body.environments.map((e: { name: string }) => e.name)).toEqual(['dev', 'prod'])
    expect(body.environments[1]).toMatchObject({ strategy: 'canary', requires_approval: true })
  })

  it('validates the slug before submitting', async () => {
    const user = signIn()
    mockApi((c) => {
      if (c.url === '/auth/me') return { status: 200, data: user }
      if (c.url === '/applications') return { status: 200, data: { items: [], total: 0, page: 1, size: 100 } }
      if (c.url === '/repositories') return { status: 200, data: [] }
      return { status: 200, data: { count: 0 } }
    })
    renderApp('/applications')
    const ui = userEvent.setup()
    await ui.click((await screen.findAllByRole('button', { name: /register application/i }))[0]!)
    const dialog = screen.getByRole('dialog')
    await ui.type(within(dialog).getByLabelText('Name (slug)'), 'a')
    expect(within(dialog).getByText(/3–50 chars/)).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Register' })).toBeDisabled()
  })
})
