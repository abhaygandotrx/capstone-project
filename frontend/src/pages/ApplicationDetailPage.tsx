import { ArrowLeft, GitBranch, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'
import { Badge, HealthBadge, PipelineStatusBadge } from '@/components/ui/Badge'
import { ConfirmDialog, Modal } from '@/components/ui/Dialog'
import { Button, Card, EmptyState, ErrorState, PageHeader, Spinner } from '@/components/ui/primitives'
import { useAuth } from '@/contexts/AuthContext'
import { useApi } from '@/hooks/useApi'
import { errorMessage } from '@/services/api'
import { applicationsApi, repositoriesApi } from '@/services/endpoints'
import type { Application, DeploymentStrategy, Environment, EnvironmentInput, EnvironmentTier } from '@/types/api'
import { timeAgo } from '@/utils/format'
import { CommitList } from './RepositoryDetailPage'

const STRATEGY_LABEL: Record<DeploymentStrategy, string> = { rolling: 'Rolling', 'blue-green': 'Blue-green', canary: 'Canary' }

function EnvironmentModal({
  app,
  env,
  onClose,
  onSaved,
}: {
  app: Application
  env: Environment | null
  onClose: () => void
  onSaved: () => void
}) {
  const [form, setForm] = useState<EnvironmentInput>(
    env ? { ...env } : { name: '', tier: 'staging', strategy: 'rolling', replicas: 2, auto_deploy: false, requires_approval: false, health_check_path: '/health' },
  )
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save() {
    setBusy(true)
    setError(null)
    try {
      if (env) {
        const { tier, strategy, replicas, auto_deploy, requires_approval, health_check_path } = form
        await applicationsApi.updateEnvironment(env.id, { tier, strategy, replicas, auto_deploy, requires_approval, health_check_path })
      } else {
        await applicationsApi.addEnvironment(app.id, { ...form, namespace: form.namespace || null })
      }
      toast.success(env ? `Environment ${env.name} updated` : `Environment ${form.name} added`)
      onSaved()
      onClose()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={env ? `Edit ${env.name}` : 'Add environment'}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant="primary" loading={busy} onClick={save} disabled={!form.name}>Save</Button></>}
    >
      <div className="space-y-3">
        {error && <div role="alert" className="rounded-lg bg-critical/10 px-3 py-2 text-xs text-critical-ink">{error}</div>}
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="label">Name</span>
            <input className="input font-mono" value={form.name} disabled={!!env} onChange={(e) => setForm({ ...form, name: e.target.value.toLowerCase() })} />
          </label>
          <label className="block">
            <span className="label">Namespace</span>
            <input className="input font-mono" value={env ? env.namespace : (form.namespace ?? '')} disabled={!!env}
              placeholder={`${app.name}-${form.name || 'env'}`} onChange={(e) => setForm({ ...form, namespace: e.target.value })} />
          </label>
          <label className="block">
            <span className="label">Tier</span>
            <select className="input" value={form.tier} onChange={(e) => setForm({ ...form, tier: e.target.value as EnvironmentTier })}>
              <option value="development">Development</option><option value="staging">Staging</option><option value="production">Production</option>
            </select>
          </label>
          <label className="block">
            <span className="label">Strategy</span>
            <select className="input" value={form.strategy} onChange={(e) => setForm({ ...form, strategy: e.target.value as DeploymentStrategy })}>
              <option value="rolling">Rolling update</option><option value="blue-green">Blue-green</option><option value="canary">Canary</option>
            </select>
          </label>
          <label className="block">
            <span className="label">Replicas</span>
            <input className="input" type="number" min={1} max={20} value={form.replicas} onChange={(e) => setForm({ ...form, replicas: Number(e.target.value) })} />
          </label>
          <label className="block">
            <span className="label">Health check path</span>
            <input className="input font-mono" value={form.health_check_path} onChange={(e) => setForm({ ...form, health_check_path: e.target.value })} />
          </label>
        </div>
        <label className="flex items-center gap-2 text-sm text-ink-2">
          <input type="checkbox" className="accent-[#338ced]" checked={!!form.auto_deploy} onChange={(e) => setForm({ ...form, auto_deploy: e.target.checked })} />
          Deploy automatically after a successful pipeline
        </label>
        <label className="flex items-center gap-2 text-sm text-ink-2">
          <input type="checkbox" className="accent-[#338ced]" checked={!!form.requires_approval} onChange={(e) => setForm({ ...form, requires_approval: e.target.checked })} />
          Require approval before deploying
        </label>
      </div>
    </Modal>
  )
}

export function ApplicationDetailPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const { can } = useAuth()
  const writable = can('applications:write')
  const { data: app, error, initialLoading, reload } = useApi(() => applicationsApi.get(id), [id], 30_000)
  const repos = useApi(repositoriesApi.list, [])
  const [editingEnv, setEditingEnv] = useState<Environment | 'new' | null>(null)
  const [deleteEnv, setDeleteEnv] = useState<Environment | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [editSource, setEditSource] = useState(false)
  const [source, setSource] = useState({ repository_id: '', branch: '', trigger_on_push: true })

  if (initialLoading) return <Spinner />
  if (error || !app) return <div className="card"><ErrorState message={error ?? 'Not found'} onRetry={reload} /></div>

  return (
    <>
      <Link to="/applications" className="mb-3 inline-flex items-center gap-1 text-xs text-ink-2 hover:text-ink">
        <ArrowLeft className="size-3.5" /> Applications
      </Link>
      <PageHeader
        title={app.display_name || app.name}
        description={app.description || <span className="font-mono">{app.name}</span>}
        actions={
          <>
            <HealthBadge status={app.health_status} />
            {writable && (
              <Button size="sm" variant="ghost" aria-label="Delete application" onClick={() => setDeleting(true)}>
                <Trash2 className="size-4" />
              </Button>
            )}
          </>
        }
      />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Card
            title="Environments"
            subtitle="Each environment maps to a Kubernetes namespace"
            bodyClassName="p-0"
            actions={writable && <Button size="sm" icon={<Plus className="size-3.5" />} onClick={() => setEditingEnv('new')}>Add</Button>}
          >
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="text-xs text-ink-2">
                  <tr className="border-b border-line">
                    <th className="px-5 py-2.5 text-left font-medium">Environment</th>
                    <th className="px-5 py-2.5 text-left font-medium">Namespace</th>
                    <th className="px-5 py-2.5 text-left font-medium">Strategy</th>
                    <th className="px-5 py-2.5 text-left font-medium">Replicas</th>
                    <th className="px-5 py-2.5 text-left font-medium">Policy</th>
                    <th className="px-5 py-2.5" />
                  </tr>
                </thead>
                <tbody>
                  {app.environments.map((e) => (
                    <tr key={e.id} className="border-b border-line last:border-0">
                      <td className="px-5 py-3">
                        <div className="font-medium">{e.name}</div>
                        <div className="text-xs text-ink-3 capitalize">{e.tier}</div>
                      </td>
                      <td className="px-5 py-3 font-mono text-xs text-ink-2">{e.namespace}</td>
                      <td className="px-5 py-3 text-ink-2">{STRATEGY_LABEL[e.strategy]}</td>
                      <td className="px-5 py-3 text-ink-2">{e.replicas}</td>
                      <td className="px-5 py-3">
                        <div className="flex flex-wrap gap-1">
                          {e.auto_deploy && <Badge tone="info">auto-deploy</Badge>}
                          {e.requires_approval && <Badge tone="warning">approval</Badge>}
                          {!e.auto_deploy && !e.requires_approval && <span className="text-xs text-ink-3">manual</span>}
                        </div>
                      </td>
                      <td className="px-5 py-3 text-right whitespace-nowrap">
                        {writable && (
                          <>
                            <Button size="sm" variant="ghost" aria-label={`Edit ${e.name}`} onClick={() => setEditingEnv(e)}><Pencil className="size-3.5" /></Button>
                            <Button size="sm" variant="ghost" aria-label={`Delete ${e.name}`} disabled={app.environments.length <= 1}
                              onClick={() => setDeleteEnv(e)}><Trash2 className="size-3.5" /></Button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="Recent commits" subtitle={app.repository ? `${app.repository.full_name} · ${app.branch}` : undefined} bodyClassName="p-0">
            {app.repository ? <CommitList repoId={app.repository.id} branch={app.branch} /> : (
              <EmptyState compact title="No repository linked" description="Link a GitHub repository to see commits and trigger pipelines on push." />
            )}
          </Card>
        </div>

        <div className="space-y-6">
          <Card
            title="Source & triggers"
            actions={writable && (
              <Button size="sm" variant="ghost" aria-label="Edit source" onClick={() => {
                setSource({ repository_id: app.repository?.id ?? '', branch: app.branch, trigger_on_push: app.build_config.trigger_on_push })
                setEditSource(true)
              }}><Pencil className="size-3.5" /></Button>
            )}
          >
            <dl className="space-y-3 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-ink-2">Repository</dt><dd className="text-right">
                {app.repository ? <Link className="text-accent hover:underline" to={`/repositories/${app.repository.id}`}>{app.repository.full_name}</Link> : '—'}
              </dd></div>
              <div className="flex justify-between gap-3"><dt className="text-ink-2">Branch</dt><dd className="flex items-center gap-1"><GitBranch className="size-3.5 text-ink-3" />{app.branch}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-ink-2">Trigger</dt><dd>{app.build_config.trigger_on_push ? 'On push (webhook)' : 'Manual only'}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-ink-2">Build preset</dt><dd className="capitalize">{app.build_config.language}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-ink-2">Jenkins job</dt><dd className="font-mono text-xs">{app.build_config.jenkins_job}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-ink-2">Dockerfile</dt><dd className="font-mono text-xs">{app.build_config.context}/{app.build_config.dockerfile}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-ink-2">Image scan gate</dt><dd>{app.build_config.fail_on_critical_vulnerabilities ? 'Fail on CRITICAL' : 'Report only'}</dd></div>
            </dl>
          </Card>
          <Card title="Latest pipeline">
            {app.latest_pipeline ? (
              <div className="flex items-center justify-between">
                <PipelineStatusBadge status={app.latest_pipeline.status} />
                <span className="text-xs text-ink-3">
                  {app.latest_pipeline.commit_sha?.slice(0, 7)} · {timeAgo(app.latest_pipeline.created_at)}
                </span>
              </div>
            ) : <p className="text-sm text-ink-3">No pipeline has run yet.</p>}
          </Card>
        </div>
      </div>

      {editingEnv && (
        <EnvironmentModal app={app} env={editingEnv === 'new' ? null : editingEnv} onClose={() => setEditingEnv(null)} onSaved={reload} />
      )}
      <Modal
        open={editSource}
        onClose={() => setEditSource(false)}
        title="Source & triggers"
        footer={<>
          <Button variant="ghost" onClick={() => setEditSource(false)}>Cancel</Button>
          <Button variant="primary" onClick={async () => {
            try {
              await applicationsApi.update(app.id, {
                repository_id: source.repository_id || null,
                branch: source.branch,
                build_config: { ...app.build_config, trigger_on_push: source.trigger_on_push },
              })
              toast.success('Source updated')
              setEditSource(false)
              await reload()
            } catch (err) {
              toast.error(errorMessage(err))
            }
          }}>Save</Button>
        </>}
      >
        <div className="space-y-3">
          <label className="block">
            <span className="label">Repository</span>
            <select className="input" value={source.repository_id} onChange={(e) => setSource({ ...source, repository_id: e.target.value })}>
              <option value="">None</option>
              {repos.data?.map((r) => <option key={r.id} value={r.id}>{r.full_name}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="label">Deployment branch</span>
            <input className="input" value={source.branch} onChange={(e) => setSource({ ...source, branch: e.target.value })} />
          </label>
          <label className="flex items-center gap-2 text-sm text-ink-2">
            <input type="checkbox" className="accent-[#338ced]" checked={source.trigger_on_push} onChange={(e) => setSource({ ...source, trigger_on_push: e.target.checked })} />
            Trigger the pipeline on push
          </label>
        </div>
      </Modal>
      <ConfirmDialog
        open={!!deleteEnv}
        onClose={() => setDeleteEnv(null)}
        title={`Delete environment ${deleteEnv?.name}?`}
        description="Deployment history for this environment is removed. Kubernetes resources are not deleted automatically."
        confirmLabel="Delete environment"
        onConfirm={async () => {
          if (!deleteEnv) return
          try {
            await applicationsApi.removeEnvironment(deleteEnv.id)
            toast.success('Environment deleted')
            await reload()
          } catch (err) {
            toast.error(errorMessage(err))
          }
        }}
      />
      <ConfirmDialog
        open={deleting}
        onClose={() => setDeleting(false)}
        title="Delete application?"
        description={<>All pipelines, deployments and environments of <strong className="text-ink">{app.name}</strong> are deleted. Audit history is kept.</>}
        confirmLabel="Delete application"
        requireText={app.name}
        onConfirm={async () => {
          try {
            await applicationsApi.remove(app.id)
            toast.success(`${app.name} deleted`)
            navigate('/applications')
          } catch (err) {
            toast.error(errorMessage(err))
          }
        }}
      />
    </>
  )
}
