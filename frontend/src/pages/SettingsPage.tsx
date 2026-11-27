import { clsx } from 'clsx'
import { KeyRound, Plug, Plus, RefreshCw, Trash2, UserRound, Users } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'
import { Badge, IntegrationBadge, JobBadge } from '@/components/ui/Badge'
import { ConfirmDialog, Modal } from '@/components/ui/Dialog'
import { Button, Card, EmptyState, ErrorState, PageHeader, Spinner } from '@/components/ui/primitives'
import { useAuth } from '@/contexts/AuthContext'
import { useApi } from '@/hooks/useApi'
import { errorMessage } from '@/services/api'
import { authApi, platformApi, usersApi } from '@/services/endpoints'
import type { Job, Role, User } from '@/types/api'
import { formatDateTime, timeAgo } from '@/utils/format'

// ── Profile ──────────────────────────────────────────────────
function ProfileTab() {
  const { user, refreshUser } = useAuth()
  const [name, setName] = useState(user?.full_name ?? '')
  const [saving, setSaving] = useState(false)
  const [pw, setPw] = useState({ current: '', next: '', confirm: '' })
  const [changing, setChanging] = useState(false)

  async function saveProfile(e: FormEvent) {
    e.preventDefault()
    setSaving(true)
    try {
      await authApi.updateProfile(name)
      await refreshUser()
      toast.success('Profile updated')
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  async function changePassword(e: FormEvent) {
    e.preventDefault()
    if (pw.next !== pw.confirm) {
      toast.error('New passwords do not match')
      return
    }
    setChanging(true)
    try {
      await authApi.changePassword(pw.current, pw.next)
      setPw({ current: '', next: '', confirm: '' })
      toast.success('Password changed')
    } catch (err) {
      toast.error(errorMessage(err))
    } finally {
      setChanging(false)
    }
  }

  if (!user) return null
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card title="Profile" subtitle="Your identity on the platform">
        <form onSubmit={saveProfile} className="space-y-4">
          <label className="block">
            <span className="label">Full name</span>
            <input className="input" value={name} onChange={(e) => setName(e.target.value)} maxLength={255} />
          </label>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div>
              <div className="label">Email</div>
              <div className="text-ink">{user.email}</div>
            </div>
            <div>
              <div className="label">Role</div>
              <Badge tone="info" className="capitalize">{user.role}</Badge>
            </div>
          </div>
          <div>
            <div className="label">Permissions ({user.permissions.length})</div>
            <div className="flex flex-wrap gap-1">
              {user.permissions.map((p) => (
                <code key={p} className="rounded bg-raised px-1.5 py-0.5 font-mono text-[11px] text-ink-2">
                  {p}
                </code>
              ))}
            </div>
          </div>
          <Button type="submit" variant="primary" loading={saving} disabled={name === user.full_name}>
            Save profile
          </Button>
        </form>
      </Card>

      <Card title="Change password" subtitle="At least 10 characters with three of: lower, upper, digit, symbol">
        <form onSubmit={changePassword} className="space-y-4">
          {(['current', 'next', 'confirm'] as const).map((field) => (
            <label key={field} className="block">
              <span className="label">
                {field === 'current' ? 'Current password' : field === 'next' ? 'New password' : 'Confirm new password'}
              </span>
              <input
                className="input"
                type="password"
                autoComplete={field === 'current' ? 'current-password' : 'new-password'}
                value={pw[field]}
                onChange={(e) => setPw({ ...pw, [field]: e.target.value })}
              />
            </label>
          ))}
          <Button
            type="submit"
            variant="primary"
            loading={changing}
            disabled={!pw.current || !pw.next || !pw.confirm}
            icon={<KeyRound className="size-4" />}
          >
            Update password
          </Button>
        </form>
      </Card>
    </div>
  )
}

// ── Users (admin) ────────────────────────────────────────────
const ROLES: { value: Role; label: string; description: string }[] = [
  { value: 'admin', label: 'Administrator', description: 'Users, infrastructure, configuration, recovery policies' },
  { value: 'developer', label: 'Developer', description: 'Applications, repositories, builds and deployments' },
  { value: 'viewer', label: 'Viewer', description: 'Read-only dashboards, monitoring, logs and incidents' },
]

function CreateUserModal({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({ email: '', full_name: '', password: '', role: 'viewer' as Role })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(e?: FormEvent) {
    e?.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await usersApi.create(form)
      toast.success(`User ${form.email} created`)
      setForm({ email: '', full_name: '', password: '', role: 'viewer' })
      onCreated()
      onClose()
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
      title="Invite user"
      description="Share the initial password securely; the user should change it after first sign-in."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="primary" loading={busy} onClick={() => submit()} disabled={!form.email || !form.password}>
            Create user
          </Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-3">
        {error && <div className="rounded-lg bg-critical/10 px-3 py-2 text-xs text-critical-ink">{error}</div>}
        <label className="block">
          <span className="label">Email</span>
          <input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </label>
        <label className="block">
          <span className="label">Full name</span>
          <input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
        </label>
        <label className="block">
          <span className="label">Initial password</span>
          <input
            className="input"
            type="password"
            autoComplete="new-password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
        </label>
        <fieldset>
          <legend className="label">Role</legend>
          <div className="space-y-1.5">
            {ROLES.map((r) => (
              <label
                key={r.value}
                className={clsx(
                  'flex cursor-pointer items-start gap-2.5 rounded-lg border px-3 py-2',
                  form.role === r.value ? 'border-accent bg-accent-soft' : 'border-line hover:border-line-strong',
                )}
              >
                <input
                  type="radio"
                  name="role"
                  className="mt-0.5 accent-[#338ced]"
                  checked={form.role === r.value}
                  onChange={() => setForm({ ...form, role: r.value })}
                />
                <span>
                  <span className="block text-sm font-medium">{r.label}</span>
                  <span className="block text-xs text-ink-2">{r.description}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        <button type="submit" hidden />
      </form>
    </Modal>
  )
}

function UsersTab() {
  const { user: me } = useAuth()
  const { data, error, initialLoading, reload } = useApi(() => usersApi.list(), [])
  const [creating, setCreating] = useState(false)
  const [toDelete, setToDelete] = useState<User | null>(null)

  async function update(u: User, body: Partial<{ role: Role; is_active: boolean }>) {
    try {
      await usersApi.update(u.id, body)
      toast.success(`Updated ${u.email}`)
      await reload()
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  return (
    <Card
      title="Users"
      subtitle="Role-based access: administrators, developers and viewers"
      bodyClassName="p-0"
      actions={
        <Button size="sm" variant="primary" icon={<Plus className="size-3.5" />} onClick={() => setCreating(true)}>
          Invite user
        </Button>
      }
    >
      {initialLoading ? (
        <Spinner />
      ) : error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : !data?.items.length ? (
        <EmptyState title="No users" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs text-ink-2">
              <tr className="border-b border-line">
                <th className="px-5 py-2.5 text-left font-medium">User</th>
                <th className="px-5 py-2.5 text-left font-medium">Role</th>
                <th className="px-5 py-2.5 text-left font-medium">Status</th>
                <th className="px-5 py-2.5 text-left font-medium">Last sign-in</th>
                <th className="px-5 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {data.items.map((u) => {
                const isMe = u.id === me?.id
                return (
                  <tr key={u.id} className="border-b border-line last:border-0">
                    <td className="px-5 py-3">
                      <div className="font-medium text-ink">
                        {u.full_name || '—'} {isMe && <span className="text-xs text-ink-3">(you)</span>}
                      </div>
                      <div className="text-xs text-ink-3">{u.email}</div>
                    </td>
                    <td className="px-5 py-3">
                      <select
                        className="input h-8 w-36 py-0"
                        value={u.role}
                        disabled={isMe}
                        aria-label={`Role for ${u.email}`}
                        onChange={(e) => update(u, { role: e.target.value as Role })}
                      >
                        {ROLES.map((r) => (
                          <option key={r.value} value={r.value}>
                            {r.label}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-5 py-3">
                      <button
                        disabled={isMe}
                        onClick={() => update(u, { is_active: !u.is_active })}
                        className="disabled:cursor-not-allowed"
                        title={isMe ? undefined : u.is_active ? 'Click to deactivate' : 'Click to activate'}
                      >
                        <Badge tone={u.is_active ? 'good' : 'neutral'}>{u.is_active ? 'Active' : 'Deactivated'}</Badge>
                      </button>
                    </td>
                    <td className="px-5 py-3 text-xs text-ink-2">
                      {u.last_login_at ? <span title={formatDateTime(u.last_login_at)}>{timeAgo(u.last_login_at)}</span> : 'Never'}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {!isMe && (
                        <Button size="sm" variant="ghost" aria-label={`Delete ${u.email}`} onClick={() => setToDelete(u)}>
                          <Trash2 className="size-4" />
                        </Button>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      <CreateUserModal open={creating} onClose={() => setCreating(false)} onCreated={reload} />
      <ConfirmDialog
        open={!!toDelete}
        onClose={() => setToDelete(null)}
        title="Delete user?"
        description={
          <>
            <strong className="text-ink">{toDelete?.email}</strong> will lose access immediately. Their audit history is
            retained. This cannot be undone.
          </>
        }
        confirmLabel="Delete user"
        requireText={toDelete?.email}
        onConfirm={async () => {
          if (!toDelete) return
          try {
            await usersApi.remove(toDelete.id)
            toast.success(`Deleted ${toDelete.email}`)
            await reload()
          } catch (err) {
            toast.error(errorMessage(err))
          }
        }}
      />
    </Card>
  )
}

// ── Integrations ─────────────────────────────────────────────
const INTEGRATION_LABELS: Record<string, string> = {
  postgresql: 'PostgreSQL',
  redis: 'Redis',
  jenkins: 'Jenkins',
  prometheus: 'Prometheus',
  loki: 'Loki',
  alertmanager: 'Alertmanager',
  grafana: 'Grafana',
  kubernetes: 'Kubernetes',
  ai: 'AI provider',
  github: 'GitHub',
}

function IntegrationsTab() {
  const { data, error, initialLoading, reload } = useApi(() => platformApi.integrations(), [])
  const [job, setJob] = useState<Job | null>(null)

  async function runBackgroundCheck() {
    try {
      let current = await platformApi.queueIntegrationCheck()
      setJob(current)
      for (let i = 0; i < 30 && (current.status === 'pending' || current.status === 'running'); i++) {
        await new Promise((r) => setTimeout(r, 1000))
        current = await platformApi.job(current.id)
        setJob(current)
      }
      if (current.status === 'succeeded') {
        toast.success('Background integration check completed')
        await reload()
      } else if (current.status === 'failed') toast.error(current.error ?? 'Background job failed')
      else toast.warning('Job still queued — is the worker running?')
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  return (
    <Card
      title="Integrations"
      subtitle="Live connectivity — a service is only “Connected” when a real request succeeds"
      bodyClassName="p-0"
      actions={
        <>
          <Button size="sm" variant="ghost" icon={<RefreshCw className="size-3.5" />} onClick={() => reload()}>
            Refresh
          </Button>
          <Button size="sm" onClick={runBackgroundCheck} disabled={job?.status === 'pending' || job?.status === 'running'}>
            Run check in worker
          </Button>
        </>
      }
    >
      {job && (
        <div className="flex items-center gap-3 border-b border-line px-5 py-2.5 text-xs text-ink-2">
          <JobBadge status={job.status} />
          <span>
            Background job <code className="font-mono text-ink-3">{job.id.slice(0, 8)}</code> ({job.type})
          </span>
        </div>
      )}
      {initialLoading ? (
        <Spinner label="Checking integrations" />
      ) : error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : (
        <ul className="divide-y divide-line">
          {data?.map((i) => (
            <li key={i.name} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
              <div className="min-w-0">
                <div className="text-sm font-medium">{INTEGRATION_LABELS[i.name] ?? i.name}</div>
                <div className="truncate text-xs text-ink-3">
                  {i.detail}
                  {i.url && <span className="font-mono"> · {i.url}</span>}
                </div>
              </div>
              <div className="flex items-center gap-3">
                {i.latency_ms != null && <span className="tabular text-xs text-ink-3">{i.latency_ms} ms</span>}
                <IntegrationBadge state={i.state} />
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="border-t border-line px-5 py-3 text-xs text-ink-3">
        Optional integrations are configured through environment variables (see <code className="font-mono">.env.example</code>).
        Secrets are never sent to the browser.
      </p>
    </Card>
  )
}

// ── Page ─────────────────────────────────────────────────────
export function SettingsPage() {
  const { can } = useAuth()
  const [params, setParams] = useSearchParams()
  const tabs = [
    { id: 'profile', label: 'Profile', icon: UserRound, show: true },
    { id: 'users', label: 'Users', icon: Users, show: can('users:manage') },
    { id: 'integrations', label: 'Integrations', icon: Plug, show: true },
  ].filter((t) => t.show)
  const active = tabs.find((t) => t.id === params.get('tab'))?.id ?? 'profile'

  return (
    <>
      <PageHeader title="Settings" description="Account, access control and platform integrations." />
      <div className="mb-6 flex gap-1 border-b border-line" role="tablist">
        {tabs.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={active === t.id}
            onClick={() => setParams({ tab: t.id })}
            className={clsx(
              '-mb-px flex items-center gap-2 border-b-2 px-3 py-2 text-sm font-medium transition-colors',
              active === t.id ? 'border-accent text-ink' : 'border-transparent text-ink-2 hover:text-ink',
            )}
          >
            <t.icon className="size-4" aria-hidden />
            {t.label}
          </button>
        ))}
      </div>
      {active === 'profile' && <ProfileTab />}
      {active === 'users' && <UsersTab />}
      {active === 'integrations' && <IntegrationsTab />}
    </>
  )
}
