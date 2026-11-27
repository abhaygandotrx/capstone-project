import { clsx } from 'clsx'
import { PlugZap, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import type { MetricValue } from '@/types/api'
import { Skeleton } from './primitives'

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  loading,
  className,
}: {
  label: string
  value: ReactNode
  hint?: ReactNode
  icon?: LucideIcon
  loading?: boolean
  className?: string
}) {
  return (
    <div className={clsx('card px-4 py-3.5', className)}>
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-ink-2">{label}</span>
        {Icon && <Icon className="size-4 text-ink-3" aria-hidden />}
      </div>
      {loading ? (
        <Skeleton className="mt-2.5 h-7 w-20" />
      ) : (
        <div className="mt-1.5 text-2xl font-semibold tracking-tight text-ink">{value}</div>
      )}
      {hint && !loading && <div className="mt-1 truncate text-xs text-ink-3">{hint}</div>}
    </div>
  )
}

/**
 * A live infrastructure metric. When the source integration is not connected, shows an explicit
 * "not connected" state with the reason — never a placeholder number.
 */
export function MetricCard({
  label,
  metric,
  icon,
  loading,
  format = (v) => `${v.toFixed(1)}${metric?.unit === '%' ? '%' : ''}`,
}: {
  label: string
  metric: MetricValue | undefined
  icon?: LucideIcon
  loading?: boolean
  format?: (v: number) => string
}) {
  if (!loading && metric && (!metric.available || metric.value == null)) {
    return (
      <StatCard
        label={label}
        icon={icon}
        value={
          <span className="inline-flex items-center gap-1.5 text-sm font-medium text-ink-3">
            <PlugZap className="size-4" aria-hidden />
            Not connected
          </span>
        }
        hint={<span title={metric.reason ?? undefined}>{metric.reason}</span>}
      />
    )
  }
  return (
    <StatCard
      label={label}
      icon={icon}
      loading={loading}
      value={metric?.value != null ? format(metric.value) : '—'}
      hint={metric?.source ? `Live · ${metric.source}` : undefined}
    />
  )
}
