import { ArrowLeft, ExternalLink, GitBranch, GitCommitHorizontal, KeyRound, RefreshCw, ShieldCheck, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/Badge'
import { CopyField } from '@/components/ui/CopyField'
import { ConfirmDialog, Modal } from '@/components/ui/Dialog'
import { Button, Card, EmptyState, ErrorState, PageHeader, Spinner } from '@/components/ui/primitives'
import { useAuth } from '@/contexts/AuthContext'
import { useApi } from '@/hooks/useApi'
import { errorMessage } from '@/services/api'
import { repositoriesApi } from '@/services/endpoints'
import { formatDateTime, timeAgo } from '@/utils/format'
import { WebhookSetup, WebhookStatusBadge } from './RepositoriesPage'

const deliveryTone = { accepted: 'good', ignored: 'neutral', rejected: 'critical', error: 'serious' } as const

export function CommitList({ repoId, branch }: { repoId: string; branch: string }) {
  const { data, error, initialLoading, reload } = useApi(() => repositoriesApi.commits(repoId, branch, 15), [repoId, branch])
  if (initialLoading) return <Spinner label="Loading commits" />
  if (error) return <ErrorState message={error} onRetry={reload} />
  if (!data?.length) return <EmptyState compact title="No commits on this branch" />
  return (
    <ul className="divide-y divide-line">
      {data.map((c, i) => (
        <li key={c.sha} className="flex items-start gap-3 px-5 py-3">
          <GitCommitHorizontal className="mt-0.5 size-4 shrink-0 text-ink-3" aria-hidden />
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm text-ink">
              {c.message}
              {i === 0 && <Badge tone="info" className="ml-2">latest</Badge>}
            </div>
            <div className="mt-0.5 text-xs text-ink-3">
              {c.author_login ?? c.author_name}
              {c.authored_at && <> · <span title={formatDateTime(c.authored_at)}>{timeAgo(c.authored_at)}</span></>}
            </div>
          </div>
          <a href={c.html_url} target="_blank" rel="noreferrer" className="font-mono text-xs text-accent hover:underline">
            {c.short_sha}
          </a>
        </li>
      ))}
    </ul>
  )
}

export function RepositoryDetailPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const { can } = useAuth()
  const writable = can('repositories:write')
  const repo = useApi(() => repositoriesApi.get(id), [id])
  const branches = useApi(() => repositoriesApi.branches(id), [id])
  const deliveries = useApi(() => repositoriesApi.deliveries(id), [id], 15_000)
  const [branch, setBranch] = useState<string | null>(null)
  const [secret, setSecret] = useState<string | null>(null)
  const [tokenOpen, setTokenOpen] = useState(false)
  const [token, setToken] = useState('')
  const [confirm, setConfirm] = useState<'delete' | 'rotate' | null>(null)
  const [busy, setBusy] = useState<string | null>(null)

  async function run(label: string, fn: () => Promise<unknown>, success: string) {
    setBusy(label)
    try {
      await fn()
      toast.success(success)
      await repo.reload()
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setBusy(null)
    }
  }

  if (repo.initialLoading) return <Spinner />
  if (repo.error || !repo.data) return <div className="card"><ErrorState message={repo.error ?? 'Not found'} onRetry={repo.reload} /></div>
  const r = repo.data
  const activeBranch = branch ?? r.default_branch

  return (
    <>
      <Link to="/repositories" className="mb-3 inline-flex items-center gap-1 text-xs text-ink-2 hover:text-ink">
        <ArrowLeft className="size-3.5" /> Repositories
      </Link>
      <PageHeader
        title={r.full_name}
        description={r.description || undefined}
        actions={
          <>
            <a href={r.html_url} target="_blank" rel="noreferrer"
              className="inline-flex h-8 items-center gap-2 rounded-lg px-3 text-xs font-medium text-ink-2 hover:bg-raised hover:text-ink">
              <ExternalLink className="size-3.5" aria-hidden /> GitHub
            </a>
            {writable && (
              <>
                <Button size="sm" loading={busy === 'sync'} icon={<RefreshCw className="size-3.5" />}
                  onClick={() => run('sync', () => repositoriesApi.sync(id), 'Repository metadata refreshed')}>
                  Sync
                </Button>
                <Button size="sm" variant="ghost" aria-label="Disconnect repository" onClick={() => setConfirm('delete')}>
                  <Trash2 className="size-4" />
                </Button>
              </>
            )}
          </>
        }
      />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Card
            title="Commit history"
            subtitle="Live from GitHub (cached for 60 s)"
            bodyClassName="p-0"
            actions={
              <select
                className="input h-8 w-48 py-0 text-xs"
                aria-label="Branch"
                value={activeBranch}
                onChange={(e) => setBranch(e.target.value)}
              >
                {(branches.data ?? [{ name: r.default_branch, sha: '', protected: false }]).map((b) => (
                  <option key={b.name} value={b.name}>{b.name}</option>
                ))}
              </select>
            }
          >
            <CommitList repoId={id} branch={activeBranch} />
          </Card>

          <Card title="Webhook deliveries" subtitle="Every signed request GitHub sent, with what it triggered" bodyClassName="p-0">
            {deliveries.initialLoading ? <Spinner /> : deliveries.error ? (
              <ErrorState message={deliveries.error} onRetry={deliveries.reload} />
            ) : !deliveries.data?.items.length ? (
              <EmptyState compact title="No deliveries yet" description="Push to a tracked branch, or use GitHub’s “Redeliver” on the ping." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="text-xs text-ink-2">
                    <tr className="border-b border-line">
                      <th className="px-5 py-2 text-left font-medium">Received</th>
                      <th className="px-5 py-2 text-left font-medium">Event</th>
                      <th className="px-5 py-2 text-left font-medium">Ref / commit</th>
                      <th className="px-5 py-2 text-left font-medium">Result</th>
                    </tr>
                  </thead>
                  <tbody>
                    {deliveries.data.items.map((d) => (
                      <tr key={d.id} className="border-b border-line last:border-0">
                        <td className="px-5 py-2.5 text-xs whitespace-nowrap text-ink-2">{formatDateTime(d.received_at)}</td>
                        <td className="px-5 py-2.5 text-xs">
                          {d.event}
                          {d.sender && <div className="text-ink-3">by {d.sender}</div>}
                        </td>
                        <td className="px-5 py-2.5 font-mono text-xs text-ink-2">
                          {d.ref?.replace('refs/heads/', '') ?? '—'} {d.commit_sha && <span className="text-ink-3">{d.commit_sha.slice(0, 7)}</span>}
                        </td>
                        <td className="px-5 py-2.5 text-xs">
                          <Badge tone={deliveryTone[d.status as keyof typeof deliveryTone] ?? 'neutral'}>{d.status}</Badge>
                          <div className="mt-1 text-ink-3">{d.detail}</div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>

        <div className="space-y-6">
          <Card title="Details">
            <dl className="space-y-3 text-sm">
              {[
                ['Default branch', <span className="flex items-center gap-1.5"><GitBranch className="size-3.5 text-ink-3" />{r.default_branch}</span>],
                ['Latest commit', r.last_commit_sha ? <code className="font-mono text-xs">{r.last_commit_sha.slice(0, 12)}</code> : '—'],
                ['Visibility', r.is_private ? 'Private' : 'Public'],
                ['Access token', r.has_token ? <Badge tone="good" icon={ShieldCheck}>Stored (encrypted)</Badge> : <span className="text-ink-3">None — public API limits apply</span>],
                ['Applications', r.applications_count],
                ['Last synced', r.last_synced_at ? timeAgo(r.last_synced_at) : '—'],
              ].map(([k, v]) => (
                <div key={k as string} className="flex items-center justify-between gap-3">
                  <dt className="text-ink-2">{k}</dt>
                  <dd className="text-right text-ink">{v}</dd>
                </div>
              ))}
            </dl>
            {writable && (
              <Button size="sm" className="mt-4 w-full" icon={<KeyRound className="size-3.5" />} onClick={() => setTokenOpen(true)}>
                {r.has_token ? 'Replace or remove token' : 'Add access token'}
              </Button>
            )}
          </Card>

          <Card title="Webhook" actions={<WebhookStatusBadge repo={r} />}>
            <div className="space-y-3">
              <CopyField label="Payload URL" value={r.webhook.payload_url} />
              <div className="text-xs text-ink-2">
                {r.webhook.registered_on_github ? 'Registered on GitHub by AutoOps.' : 'Not registered automatically — configure it in GitHub, or register it here with a token.'}
                {r.webhook.last_delivery_at && <div className="mt-1 text-ink-3">Last delivery: {r.webhook.last_event} · {timeAgo(r.webhook.last_delivery_at)} · {r.webhook.last_status}</div>}
              </div>
              {secret && <WebhookSetup repo={r} secret={secret} />}
              {writable && (
                <div className="flex flex-wrap gap-2">
                  {!r.webhook.registered_on_github && (
                    <Button size="sm" variant="primary" loading={busy === 'register'} disabled={!r.has_token}
                      title={r.has_token ? undefined : 'Requires an access token'}
                      onClick={() => run('register', () => repositoriesApi.registerWebhook(id), 'Webhook registered on GitHub')}>
                      Register on GitHub
                    </Button>
                  )}
                  <Button size="sm" onClick={() => setConfirm('rotate')}>Rotate secret</Button>
                </div>
              )}
            </div>
          </Card>
        </div>
      </div>

      <Modal
        open={tokenOpen}
        onClose={() => setTokenOpen(false)}
        title="Repository access token"
        description="The token is validated against GitHub, stored encrypted and never displayed."
        footer={
          <>
            {r.has_token && (
              <Button variant="ghost" className="mr-auto text-critical-ink" onClick={async () => {
                await run('token', () => repositoriesApi.setToken(id, null), 'Token removed')
                setTokenOpen(false)
              }}>Remove token</Button>
            )}
            <Button variant="ghost" onClick={() => setTokenOpen(false)}>Cancel</Button>
            <Button variant="primary" loading={busy === 'token'} disabled={!token} onClick={async () => {
              await run('token', () => repositoriesApi.setToken(id, token), 'Token saved')
              setToken('')
              setTokenOpen(false)
            }}>Save token</Button>
          </>
        }
      >
        <input className="input" type="password" autoComplete="off" placeholder="github_pat_…" value={token} onChange={(e) => setToken(e.target.value)} />
      </Modal>

      <ConfirmDialog
        open={confirm === 'rotate'}
        onClose={() => setConfirm(null)}
        title="Rotate webhook secret?"
        description={r.webhook.registered_on_github
          ? 'A new secret is generated and updated on GitHub automatically.'
          : 'Deliveries signed with the old secret will be rejected until you paste the new secret into GitHub.'}
        confirmLabel="Rotate secret"
        onConfirm={async () => {
          try {
            const res = await repositoriesApi.rotateSecret(id)
            setSecret(res.webhook_secret)
            toast.success('New webhook secret generated')
          } catch (err) {
            toast.error(errorMessage(err))
          }
        }}
      />
      <ConfirmDialog
        open={confirm === 'delete'}
        onClose={() => setConfirm(null)}
        title="Disconnect repository?"
        description={<>Applications using <strong className="text-ink">{r.full_name}</strong> stop receiving automatic pipelines. Webhook history is deleted.</>}
        confirmLabel="Disconnect"
        requireText={r.full_name}
        onConfirm={async () => {
          try {
            await repositoriesApi.remove(id)
            toast.success(`${r.full_name} disconnected`)
            navigate('/repositories')
          } catch (err) {
            toast.error(errorMessage(err))
          }
        }}
      />
    </>
  )
}
