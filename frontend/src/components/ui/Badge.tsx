import { clsx } from 'clsx'
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  CircleDashed,
  CircleDot,
  Info,
  Loader2,
  MinusCircle,
  PauseCircle,
  RotateCcw,
  Ban,
  HelpCircle,
  Plug,
  XCircle,
  type LucideIcon,
} from 'lucide-react'
import type { ReactNode } from 'react'
import type {
  DeploymentStatus,
  HealthStatus,
  IntegrationState,
  IncidentStatus,
  JobStatus,
  PipelineStatus,
  Severity,
} from '@/types/api'

type Tone = 'good' | 'warning' | 'serious' | 'critical' | 'info' | 'neutral'

const toneClass: Record<Tone, string> = {
  good: 'bg-good/12 text-good-ink ring-good/25',
  warning: 'bg-warning/12 text-warning ring-warning/25',
  serious: 'bg-serious/12 text-serious ring-serious/25',
  critical: 'bg-critical/14 text-critical-ink ring-critical/30',
  info: 'bg-accent-soft text-accent-hover ring-accent/25',
  neutral: 'bg-white/[0.05] text-ink-2 ring-white/10',
}

/** Status is never conveyed by color alone — every badge carries an icon and a text label. */
export function Badge({
  tone = 'neutral',
  icon: Icon,
  spin,
  children,
  className,
}: {
  tone?: Tone
  icon?: LucideIcon
  spin?: boolean
  children: ReactNode
  className?: string
}) {
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium whitespace-nowrap ring-1 ring-inset',
        toneClass[tone],
        className,
      )}
    >
      {Icon && <Icon className={clsx('size-3', spin && 'animate-spin')} aria-hidden />}
      {children}
    </span>
  )
}

const severityMap: Record<Severity, [Tone, LucideIcon]> = {
  critical: ['critical', AlertOctagon],
  high: ['serious', AlertTriangle],
  medium: ['warning', AlertTriangle],
  low: ['info', Info],
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  const [tone, icon] = severityMap[severity]
  return (
    <Badge tone={tone} icon={icon}>
      {severity[0]!.toUpperCase() + severity.slice(1)}
    </Badge>
  )
}

const incidentMap: Record<IncidentStatus, [Tone, LucideIcon, string]> = {
  detected: ['critical', CircleDot, 'Detected'],
  investigating: ['warning', Loader2, 'Investigating'],
  resolved: ['good', CheckCircle2, 'Resolved'],
  closed: ['neutral', MinusCircle, 'Closed'],
}

export function IncidentStatusBadge({ status }: { status: IncidentStatus }) {
  const [tone, icon, label] = incidentMap[status]
  return (
    <Badge tone={tone} icon={icon}>
      {label}
    </Badge>
  )
}

const deploymentMap: Record<DeploymentStatus, [Tone, LucideIcon, string, boolean?]> = {
  pending: ['neutral', CircleDashed, 'Pending'],
  in_progress: ['info', Loader2, 'In progress', true],
  paused: ['warning', PauseCircle, 'Paused'],
  succeeded: ['good', CheckCircle2, 'Succeeded'],
  failed: ['critical', XCircle, 'Failed'],
  rolled_back: ['serious', RotateCcw, 'Rolled back'],
}

export function DeploymentStatusBadge({ status }: { status: DeploymentStatus }) {
  const [tone, icon, label, spin] = deploymentMap[status]
  return (
    <Badge tone={tone} icon={icon} spin={spin}>
      {label}
    </Badge>
  )
}

const integrationMap: Record<IntegrationState, [Tone, LucideIcon, string]> = {
  connected: ['good', CheckCircle2, 'Connected'],
  degraded: ['warning', AlertTriangle, 'Degraded'],
  unavailable: ['critical', XCircle, 'Unavailable'],
  not_configured: ['neutral', MinusCircle, 'Not configured'],
}

export function IntegrationBadge({ state }: { state: IntegrationState }) {
  const [tone, icon, label] = integrationMap[state]
  return (
    <Badge tone={tone} icon={icon}>
      {label}
    </Badge>
  )
}

const jobMap: Record<JobStatus, [Tone, LucideIcon, string, boolean?]> = {
  pending: ['neutral', CircleDashed, 'Queued'],
  running: ['info', Loader2, 'Running', true],
  succeeded: ['good', CheckCircle2, 'Succeeded'],
  failed: ['critical', XCircle, 'Failed'],
}

export function JobBadge({ status }: { status: JobStatus }) {
  const [tone, icon, label, spin] = jobMap[status]
  return (
    <Badge tone={tone} icon={icon} spin={spin}>
      {label}
    </Badge>
  )
}

const pipelineMap: Record<PipelineStatus, [Tone, LucideIcon, string, boolean?]> = {
  queued: ['neutral', CircleDashed, 'Queued'],
  running: ['info', Loader2, 'Running', true],
  success: ['good', CheckCircle2, 'Success'],
  failed: ['critical', XCircle, 'Failed'],
  unstable: ['warning', AlertTriangle, 'Unstable'],
  aborted: ['neutral', Ban, 'Aborted'],
  error: ['serious', Plug, 'Not run'],
}

/** "error" means the pipeline could not be executed (e.g. Jenkins unavailable) — not a failed build. */
export function PipelineStatusBadge({ status }: { status: PipelineStatus }) {
  const [tone, icon, label, spin] = pipelineMap[status]
  return (
    <Badge tone={tone} icon={icon} spin={spin}>
      {label}
    </Badge>
  )
}

const healthMap: Record<HealthStatus, [Tone, LucideIcon, string]> = {
  healthy: ['good', CheckCircle2, 'Healthy'],
  degraded: ['warning', AlertTriangle, 'Degraded'],
  unhealthy: ['critical', XCircle, 'Unhealthy'],
  unknown: ['neutral', HelpCircle, 'Unknown'],
}

export function HealthBadge({ status }: { status: HealthStatus }) {
  const [tone, icon, label] = healthMap[status]
  return (
    <Badge tone={tone} icon={icon}>
      {label}
    </Badge>
  )
}
