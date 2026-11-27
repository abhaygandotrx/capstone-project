import { Activity, Bot, GitBranch, Lock, ShieldCheck } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/primitives'
import { useAuth } from '@/contexts/AuthContext'
import { errorMessage } from '@/services/api'

const highlights = [
  { icon: GitBranch, text: 'Jenkins CI/CD with security gates on every build' },
  { icon: Activity, text: 'Prometheus, Grafana & Loki observability' },
  { icon: Bot, text: 'AI root-cause analysis with evidence' },
  { icon: ShieldCheck, text: 'Allowlisted, approval-gated self-healing' },
]

export function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const from = (location.state as { from?: string } | null)?.from ?? '/'
  if (user) return <Navigate to={from} replace />

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await login(email.trim(), password)
      navigate(from, { replace: true })
    } catch (err) {
      setError(errorMessage(err, 'Sign-in failed'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden border-r border-line bg-surface lg:flex lg:flex-col lg:justify-between lg:p-12">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.35]"
          style={{
            backgroundImage:
              'radial-gradient(circle at 20% 10%, rgba(51,140,237,0.25), transparent 45%), linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px)',
            backgroundSize: 'auto, 32px 32px, 32px 32px',
          }}
        />
        <div className="relative flex items-center gap-2.5">
          <div className="flex size-8 items-center justify-center rounded-lg bg-gradient-to-br from-[#338ced] to-[#1757ac] font-bold text-white">
            A
          </div>
          <span className="font-semibold tracking-tight">AutoOps AI</span>
        </div>
        <div className="relative max-w-md">
          <h1 className="text-3xl leading-tight font-semibold tracking-tight">
            Ship, observe and recover — <span className="text-accent">automatically.</span>
          </h1>
          <p className="mt-3 text-sm text-ink-2">
            One control plane for the delivery lifecycle: from commit to canary, from alert to verified recovery.
          </p>
          <ul className="mt-8 space-y-3">
            {highlights.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-sm text-ink-2">
                <span className="flex size-7 items-center justify-center rounded-lg border border-line bg-raised">
                  <Icon className="size-3.5 text-accent" aria-hidden />
                </span>
                {text}
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-ink-3">Capstone project · AI-powered self-healing DevOps platform</p>
      </div>

      <div className="flex items-center justify-center p-6">
        <form onSubmit={onSubmit} className="w-full max-w-sm" noValidate>
          <div className="mb-8">
            <div className="mb-4 flex size-10 items-center justify-center rounded-xl border border-line bg-raised">
              <Lock className="size-4 text-ink-2" aria-hidden />
            </div>
            <h2 className="text-xl font-semibold tracking-tight">Sign in</h2>
            <p className="mt-1 text-sm text-ink-2">Use the account issued by your platform administrator.</p>
          </div>

          {error && (
            <div role="alert" className="mb-4 rounded-lg border border-critical/30 bg-critical/10 px-3 py-2 text-sm text-critical-ink">
              {error}
            </div>
          )}

          <label className="mb-4 block">
            <span className="label">Email</span>
            <input
              className="input"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoFocus
            />
          </label>
          <label className="mb-6 block">
            <span className="label">Password</span>
            <input
              className="input"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          <Button type="submit" variant="primary" className="w-full" loading={submitting} disabled={!email || !password}>
            Sign in
          </Button>
        </form>
      </div>
    </div>
  )
}
