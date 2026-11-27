import { GitFork, Lock, Plus, Star, Unlock, Webhook } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/Badge'
import { CopyField } from '@/components/ui/CopyField'
import { Modal } from '@/components/ui/Dialog'
import { Button, EmptyState, ErrorState, PageHeader, Skeleton } from '@/components/ui/primitives'
import { useAuth } from '@/contexts/AuthContext'
import { useApi } from '@/hooks/useApi'
import { errorMessage } from '@/services/api'
import { repositoriesApi } from '@/services/endpoints'
import type { Repository, RepositoryCreated } from '@/types/api'
import { timeAgo } from '@/utils/format'

export function WebhookStatusBadge({ repo }: { repo: Repository }) {
  const w = repo.webhook
  if (w.last_status === 'rejected') return <Badge tone="critical" icon={Webhook}>Signature rejected</Badge>
  if (w.active) return <Badge tone="good" icon={Webhook}>Webhook active</Badge>
  return <Badge tone="neutral" icon={Webhook}>Awaiting first delivery</Badge>
}

/** Webhook setup instructions shown once after connecting (the secret is never retrievable again). */
export function WebhookSetup({ repo, secret }: { repo: Repository; secret: string }) {
  return (
    <div className="space-y-3">
      <div className="rounded-lg border border-warning/30 bg-warning/5 px-3 py-2 text-xs text-ink-2">
        Copy the secret now — for security it is stored encrypted and <strong className="text-ink">will not be shown
        again</strong>. You can rotate it later from the repository page.
      </div>
      <CopyField label="Payload URL" value={repo.webhook.payload_url} />
      <CopyField label="Secret" value={secret} secret />
      <ol className="list-decimal space-y-1 pl-5 text-xs text-ink-2">
        <li>
          In GitHub open{' '}
          <a className="text-accent hover:underline" href={`${repo.html_url}/settings/hooks/new`} target="_blank" rel="noreferrer">
            {repo.full_name} → Settings → Webhooks → Add webhook
          </a>
          .
        </li>
        <li>Paste the payload URL and secret, set content type to <code className="font-mono">application/json</code>.</li>
        <li>Choose “Just the push event”, keep SSL verification on, and save. GitHub sends a ping immediately.</li>
      </ol>
      <p className="text-xs text-ink-3">
        Running locally? GitHub can’t reach localhost — forward deliveries with a relay such as smee.io and set
        <code className="mx-1 font-mono">PUBLIC_API_URL</code>accordingly (see docs/INSTALLATION.md).
      </p>
    </div>
  )
}

function ConnectModal({ open, onClose, onConnected }: { open: boolean; onClose: () => void; onConnected: () => void }) {
  const [repo, setRepo] = useState('')
  const [token, setToken] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [created, setCreated] = useState<RepositoryCreated | null>(null)
  const navigate = useNavigate()

  function close() {
    setRepo('')
    setToken('')
    setError(null)
    setCreated(null)
    onClose()
  }

  async function submit(e?: FormEvent) {
    e?.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const result = await repositoriesApi.connect(repo.trim(), token.trim() || undefined)
      setCreated(result)
      setToken('')
      onConnected()
      toast.success(`Connected ${result.full_name}`)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (created) {
    return (
      <Modal
        open={open}
        onClose={close}
        width="max-w-lg"
        title={`${created.full_name} connected`}
        description="Configure the GitHub webhook so pushes trigger pipelines automatically."
        footer={
          <Button variant="primary" onClick={() => { const id = created.id; close(); navigate(`/repositories/${id}`) }}>
            I’ve saved the secret
          </Button>
        }
      >
        <WebhookSetup repo={created} secret={created.webhook_secret} />
      </Modal>
    )
  }

  return (
    <Modal
      open={open}
      onClose={close}
      title="Connect a GitHub repository"
      description="Access is validated against the GitHub API before the repository is saved."
      footer={
        <>
          <Button variant="ghost" onClick={close}>Cancel</Button>
          <Button variant="primary" loading={busy} disabled={!repo.trim()} onClick={() => submit()}>
            Connect
          </Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4">
        {error && <div role="alert" className="rounded-lg bg-critical/10 px-3 py-2 text-xs text-critical-ink">{error}</div>}
        <label className="block">
          <span className="label">Repository</span>
          <input className="input" placeholder="owner/name or https://github.com/owner/name" value={repo}
            onChange={(e) => setRepo(e.target.value)} autoFocus />
        </label>
        <label className="block">
          <span className="label">Access token (optional)</span>
          <input className="input" type="password" autoComplete="off" placeholder="github_pat_…" value={token}
            onChange={(e) => setToken(e.target.value)} />
          <span className="mt-1 block text-[11px] text-ink-3">
            Needed for private repositories and automatic webhook registration. Use a fine-grained token scoped to this
            repository (Contents: read, Metadata: read, Webhooks: read &amp; write). Encrypted at rest; never shown again.
          </span>
        </label>
        <button type="submit" hidden />
      </form>
    </Modal>
  )
}

export function RepositoriesPage() {
  const { can } = useAuth()
  const { data, error, initialLoading, reload } = useApi(repositoriesApi.list, [])
  const [connecting, setConnecting] = useState(false)

  return (
    <>
      <PageHeader
        title="Repositories"
        description="GitHub repositories connected to AutoOps. Pushes to tracked branches trigger pipelines via signed webhooks."
        actions={
          can('repositories:write') && (
            <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => setConnecting(true)}>
              Connect repository
            </Button>
          )
        }
      />
      {initialLoading ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-40" />)}
        </div>
      ) : error ? (
        <div className="card"><ErrorState message={error} onRetry={reload} /></div>
      ) : !data?.length ? (
        <div className="card">
          <EmptyState
            icon={<GitFork className="size-5" />}
            title="No repositories connected"
            description="Connect a GitHub repository to register applications and trigger pipelines on push."
            action={can('repositories:write') && (
              <Button variant="primary" onClick={() => setConnecting(true)}>Connect repository</Button>
            )}
          />
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {data.map((r) => (
            <Link key={r.id} to={`/repositories/${r.id}`} className="card group flex flex-col p-5 transition-colors hover:border-line-strong">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="truncate text-sm font-semibold group-hover:text-accent">{r.full_name}</div>
                  <div className="mt-0.5 line-clamp-2 text-xs text-ink-2">{r.description || 'No description'}</div>
                </div>
                {r.is_private ? <Lock className="size-4 shrink-0 text-ink-3" aria-label="Private" /> :
                  <Unlock className="size-4 shrink-0 text-ink-3" aria-label="Public" />}
              </div>
              <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-3">
                {r.language && <span>{r.language}</span>}
                <span className="flex items-center gap-1"><Star className="size-3" aria-hidden />{r.stars}</span>
                <span>{r.applications_count} app{r.applications_count === 1 ? '' : 's'}</span>
                {r.last_commit_sha && <code className="font-mono">{r.default_branch}@{r.last_commit_sha.slice(0, 7)}</code>}
              </div>
              <div className="mt-auto flex items-center justify-between pt-4">
                <WebhookStatusBadge repo={r} />
                <span className="text-[11px] text-ink-3">
                  {r.webhook.last_delivery_at ? `last push ${timeAgo(r.webhook.last_delivery_at)}` : `added ${timeAgo(r.created_at)}`}
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
      <ConnectModal open={connecting} onClose={() => setConnecting(false)} onConnected={reload} />
    </>
  )
}
