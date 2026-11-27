import { AppWindow, GitBranch, Plus, Search } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { HealthBadge, PipelineStatusBadge } from '@/components/ui/Badge'
import { Modal } from '@/components/ui/Dialog'
import { Button, Card, EmptyState, ErrorState, PageHeader, Spinner } from '@/components/ui/primitives'
import { useAuth } from '@/contexts/AuthContext'
import { useApi } from '@/hooks/useApi'
import { errorMessage } from '@/services/api'
import { applicationsApi, repositoriesApi } from '@/services/endpoints'
import type { BuildConfig, DeploymentStrategy } from '@/types/api'
import { timeAgo } from '@/utils/format'

const SLUG = /^[a-z][a-z0-9-]{1,48}[a-z0-9]$/

function RegisterModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate()
  const repos = useApi(() => (open ? repositoriesApi.list() : Promise.resolve([])), [open])
  const [form, setForm] = useState({
    name: '',
    display_name: '',
    description: '',
    repository_id: '',
    branch: 'main',
    language: 'python' as BuildConfig['language'],
    trigger_on_push: true,
    strategy: 'rolling' as DeploymentStrategy,
  })
  const branches = useApi(
    () => (form.repository_id ? repositoriesApi.branches(form.repository_id) : Promise.resolve([])),
    [form.repository_id],
  )
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Default the branch to the repository's default branch when a repository is chosen.
  useEffect(() => {
    const repo = repos.data?.find((r) => r.id === form.repository_id)
    if (repo) setForm((f) => ({ ...f, branch: repo.default_branch }))
  }, [form.repository_id, repos.data])

  const nameValid = SLUG.test(form.name)

  async function submit(e?: FormEvent) {
    e?.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const app = await applicationsApi.create({
        name: form.name,
        display_name: form.display_name || form.name,
        description: form.description,
        repository_id: form.repository_id || null,
        branch: form.branch,
        build_config: { language: form.language, trigger_on_push: form.trigger_on_push },
        environments: [
          { name: 'dev', tier: 'development', auto_deploy: true, strategy: 'rolling' },
          { name: 'prod', tier: 'production', strategy: form.strategy, requires_approval: true },
        ],
      })
      toast.success(`Application ${app.name} registered`)
      onClose()
      navigate(`/applications/${app.id}`)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      width="max-w-lg"
      title="Register application"
      description="Creates a development environment (auto-deploy) and a production environment (approval required)."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button variant="primary" loading={busy} disabled={!nameValid} onClick={() => submit()}>Register</Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="rounded-lg bg-critical/10 px-3 py-2 text-xs text-critical-ink">{error}</div>}
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="label">Name (slug)</span>
            <input className="input font-mono" placeholder="payments-api" value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value.toLowerCase() })} autoFocus />
            {form.name && !nameValid && (
              <span className="mt-1 block text-[11px] text-critical-ink">3–50 chars: lowercase letters, digits, hyphens</span>
            )}
          </label>
          <label className="block">
            <span className="label">Display name</span>
            <input className="input" placeholder="Payments API" value={form.display_name}
              onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
          </label>
        </div>
        <label className="block">
          <span className="label">Description</span>
          <input className="input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </label>
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="label">Repository</span>
            <select className="input" value={form.repository_id} onChange={(e) => setForm({ ...form, repository_id: e.target.value })}>
              <option value="">None (connect later)</option>
              {repos.data?.map((r) => <option key={r.id} value={r.id}>{r.full_name}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="label">Deployment branch</span>
            {form.repository_id && branches.data?.length ? (
              <select className="input" value={form.branch} onChange={(e) => setForm({ ...form, branch: e.target.value })}>
                {branches.data.map((b) => <option key={b.name} value={b.name}>{b.name}</option>)}
              </select>
            ) : (
              <input className="input" value={form.branch} onChange={(e) => setForm({ ...form, branch: e.target.value })}
                disabled={!!form.repository_id && branches.loading} />
            )}
          </label>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="label">Build preset</span>
            <select className="input" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value as BuildConfig['language'] })}>
              <option value="python">Python (pip, ruff, pytest, bandit)</option>
              <option value="node">Node.js (npm ci, lint, test)</option>
              <option value="generic">Generic (Dockerfile only)</option>
            </select>
          </label>
          <label className="block">
            <span className="label">Production strategy</span>
            <select className="input" value={form.strategy} onChange={(e) => setForm({ ...form, strategy: e.target.value as DeploymentStrategy })}>
              <option value="rolling">Rolling update</option>
              <option value="blue-green">Blue-green</option>
              <option value="canary">Canary</option>
            </select>
          </label>
        </div>
        <label className="flex items-center gap-2 text-sm text-ink-2">
          <input type="checkbox" className="accent-[#338ced]" checked={form.trigger_on_push}
            onChange={(e) => setForm({ ...form, trigger_on_push: e.target.checked })} />
          Run the pipeline automatically on every push to the deployment branch
        </label>
        <button type="submit" hidden />
      </form>
    </Modal>
  )
}

export function ApplicationsPage() {
  const { can } = useAuth()
  const [q, setQ] = useState('')
  const [query, setQuery] = useState('')
  const [registering, setRegistering] = useState(false)
  useEffect(() => {
    const t = setTimeout(() => setQuery(q), 300)
    return () => clearTimeout(t)
  }, [q])
  const { data, error, initialLoading, reload } = useApi(() => applicationsApi.list({ q: query || undefined, size: 100 }), [query], 30_000)

  return (
    <>
      <PageHeader
        title="Applications"
        description="Services managed by AutoOps: source, build configuration and deployment environments."
        actions={can('applications:write') && (
          <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setRegistering(true)}>Register application</Button>
        )}
      />
      <Card bodyClassName="p-0">
        <div className="border-b border-line p-4">
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-ink-3" />
            <input className="input pl-9" placeholder="Search applications" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search applications" />
          </div>
        </div>
        {initialLoading ? <Spinner /> : error ? <ErrorState message={error} onRetry={reload} /> : !data?.items.length ? (
          <EmptyState
            icon={<AppWindow className="size-5" />}
            title={query ? 'No matching applications' : 'No applications yet'}
            description={query ? undefined : 'Register an application and link it to a GitHub repository to start delivering it.'}
            action={!query && can('applications:write') && <Button variant="primary" onClick={() => setRegistering(true)}>Register application</Button>}
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs text-ink-2">
                <tr className="border-b border-line">
                  <th className="px-5 py-2.5 text-left font-medium">Application</th>
                  <th className="px-5 py-2.5 text-left font-medium">Source</th>
                  <th className="px-5 py-2.5 text-left font-medium">Environments</th>
                  <th className="px-5 py-2.5 text-left font-medium">Last pipeline</th>
                  <th className="px-5 py-2.5 text-left font-medium">Health</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((a) => (
                  <tr key={a.id} className="border-b border-line last:border-0 hover:bg-raised/50">
                    <td className="px-5 py-3">
                      <Link to={`/applications/${a.id}`} className="font-medium text-ink hover:text-accent">{a.display_name || a.name}</Link>
                      <div className="font-mono text-xs text-ink-3">{a.name}</div>
                    </td>
                    <td className="px-5 py-3 text-xs">
                      {a.repository ? (
                        <>
                          <div className="text-ink-2">{a.repository.full_name}</div>
                          <div className="flex items-center gap-1 text-ink-3"><GitBranch className="size-3" />{a.branch}</div>
                        </>
                      ) : <span className="text-ink-3">No repository</span>}
                    </td>
                    <td className="px-5 py-3">
                      <div className="flex flex-wrap gap-1">
                        {a.environments.map((e) => (
                          <span key={e.id} className="rounded bg-raised px-1.5 py-0.5 text-[11px] text-ink-2 ring-1 ring-line">{e.name}</span>
                        ))}
                      </div>
                    </td>
                    <td className="px-5 py-3">
                      {a.latest_pipeline ? (
                        <div className="flex items-center gap-2">
                          <PipelineStatusBadge status={a.latest_pipeline.status} />
                          <span className="text-xs text-ink-3">{timeAgo(a.latest_pipeline.created_at)}</span>
                        </div>
                      ) : <span className="text-xs text-ink-3">Never run</span>}
                    </td>
                    <td className="px-5 py-3"><HealthBadge status={a.health_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {registering && <RegisterModal open onClose={() => { setRegistering(false); void reload() }} />}
    </>
  )
}
