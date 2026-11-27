import {
  AppWindow,
  Boxes,
  CheckCircle2,
  Clock,
  Cpu,
  GitBranch,
  HeartPulse,
  MemoryStick,
  RefreshCw,
  Rocket,
  Siren,
  TriangleAlert,
  XCircle,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { StackedDailyChart } from '@/components/charts/StackedDailyChart'
import { DeploymentStatusBadge, IncidentStatusBadge, SeverityBadge } from '@/components/ui/Badge'
import { Button, Card, EmptyState, ErrorState, PageHeader, Skeleton } from '@/components/ui/primitives'
import { MetricCard, StatCard } from '@/components/ui/StatCard'
import { useApi } from '@/hooks/useApi'
import { platformApi } from '@/services/endpoints'
import type { Overview } from '@/types/api'
import { formatDuration, humanizeAction, timeAgo } from '@/utils/format'

// Validated against the dark chart surface (#12151b) — see docs: categorical slots 1–3 pass all-pairs CVD checks.
const DEPLOYMENT_SERIES = [
  { key: 'succeeded', label: 'Succeeded', color: '#338ced' },
  { key: 'failed', label: 'Failed', color: '#e76624' },
  { key: 'rolled_back', label: 'Rolled back', color: '#00a888' },
]
// Severity is ordinal → one-hue ramp, more severe = brighter on the dark surface.
const INCIDENT_SERIES = [
  { key: 'low', label: 'Low', color: '#1757ac' },
  { key: 'medium', label: 'Medium', color: '#2370cd' },
  { key: 'high', label: 'High', color: '#6aabf1' },
  { key: 'critical', label: 'Critical', color: '#b6d5f8' },
]

function KpiRow({ data, loading }: { data: Overview | null; loading: boolean }) {
  const d = data
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
      <StatCard label="Applications" icon={AppWindow} loading={loading} value={d?.applications_total ?? 0}
        hint={d && `${d.unknown_services} awaiting first health check`} />
      <StatCard label="Active deployments" icon={Rocket} loading={loading} value={d?.active_deployments ?? 0}
        hint="Pending, in progress or paused" />
      <StatCard label="Healthy services" icon={CheckCircle2} loading={loading} value={d?.healthy_services ?? 0}
        hint={d && `of ${d.applications_total} registered`} />
      <StatCard
        label="Unhealthy services"
        icon={XCircle}
        loading={loading}
        value={<span className={d?.unhealthy_services ? 'text-critical-ink' : undefined}>{d?.unhealthy_services ?? 0}</span>}
        hint="Degraded or failing health checks"
      />
      <StatCard
        label="Pipeline success"
        icon={GitBranch}
        loading={loading}
        value={d?.pipeline_success_rate != null ? `${d.pipeline_success_rate}%` : '—'}
        hint={d && (d.pipelines_finished_30d ? `${d.pipelines_finished_30d} runs · last 30 days` : 'No finished runs yet')}
      />
      <StatCard
        label="Avg deploy time"
        icon={Clock}
        loading={loading}
        value={formatDuration(d?.avg_deployment_duration_seconds)}
        hint="Successful deployments · 30 days"
      />
    </div>
  )
}

function InfraRow({ data, loading }: { data: Overview | null; loading: boolean }) {
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
      <MetricCard label="Cluster health" icon={HeartPulse} metric={data?.cluster_health} loading={loading} />
      <MetricCard label="Running containers" icon={Boxes} metric={data?.running_containers} loading={loading}
        format={(v) => v.toFixed(0)} />
      <MetricCard label="CPU utilization" icon={Cpu} metric={data?.cpu_utilization} loading={loading} />
      <MetricCard label="Memory utilization" icon={MemoryStick} metric={data?.memory_utilization} loading={loading} />
      <MetricCard label="HTTP error rate" icon={TriangleAlert} metric={data?.error_rate} loading={loading}
        format={(v) => `${v.toFixed(2)}%`} />
    </div>
  )
}

function ListSkeleton() {
  return (
    <div className="space-y-3">
      {Array.from({ length: 4 }, (_, i) => (
        <Skeleton key={i} className="h-9" />
      ))}
    </div>
  )
}

export function OverviewPage() {
  const { data, error, initialLoading, loading, reload } = useApi(platformApi.overview, [], 30_000)

  return (
    <>
      <PageHeader
        title="Overview"
        description={
          data ? `Live platform state · updated ${timeAgo(data.generated_at)} · refreshes every 30s` : 'Live platform state'
        }
        actions={
          <Button size="sm" onClick={reload} loading={loading && !initialLoading} icon={<RefreshCw className="size-3.5" />}>
            Refresh
          </Button>
        }
      />

      {error && !data ? (
        <div className="card">
          <ErrorState message={error} onRetry={reload} />
        </div>
      ) : (
        <div className="space-y-6">
          <KpiRow data={data} loading={initialLoading} />

          <section aria-labelledby="infra-heading">
            <h2 id="infra-heading" className="mb-2.5 text-xs font-semibold tracking-wider text-ink-3 uppercase">
              Infrastructure
            </h2>
            <InfraRow data={data} loading={initialLoading} />
          </section>

          <div className="grid gap-6 xl:grid-cols-2">
            <Card title="Deployment history" subtitle="Completed deployments per day · last 14 days">
              {initialLoading ? (
                <Skeleton className="h-[220px]" />
              ) : (
                <StackedDailyChart
                  data={data?.deployment_history ?? []}
                  series={DEPLOYMENT_SERIES}
                  emptyTitle="No deployments in the last 14 days"
                  emptyDescription="Deployments triggered from pipelines or the Deployments page will be charted here."
                />
              )}
            </Card>
            <Card title="Incident trend" subtitle="Incidents detected per day by severity · last 14 days">
              {initialLoading ? (
                <Skeleton className="h-[220px]" />
              ) : (
                <StackedDailyChart
                  data={data?.incident_trend ?? []}
                  series={INCIDENT_SERIES}
                  emptyTitle="No incidents in the last 14 days"
                  emptyDescription="Incidents raised by Alertmanager, health checks or Kubernetes events appear here."
                />
              )}
            </Card>
          </div>

          <div className="grid gap-6 xl:grid-cols-3">
            <Card title="Recent deployments" className="xl:col-span-1" bodyClassName="p-0">
              {initialLoading ? (
                <div className="p-5"><ListSkeleton /></div>
              ) : data?.recent_deployments.length ? (
                <ul className="divide-y divide-line">
                  {data.recent_deployments.map((d) => (
                    <li key={d.id} className="flex items-center justify-between gap-3 px-5 py-3">
                      <div className="min-w-0">
                        <div className="truncate text-sm font-medium">
                          {d.application} <span className="font-mono text-xs text-ink-3">{d.version}</span>
                        </div>
                        <div className="text-xs text-ink-3">
                          {d.environment} · {d.strategy} · {timeAgo(d.created_at)}
                        </div>
                      </div>
                      <DeploymentStatusBadge status={d.status} />
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState compact icon={<Rocket className="size-5" />} title="No deployments yet" />
              )}
            </Card>

            <Card title="Recent incidents" className="xl:col-span-1" bodyClassName="p-0">
              {initialLoading ? (
                <div className="p-5"><ListSkeleton /></div>
              ) : data?.recent_incidents.length ? (
                <ul className="divide-y divide-line">
                  {data.recent_incidents.map((i) => (
                    <li key={i.id} className="px-5 py-3">
                      <div className="flex items-center justify-between gap-3">
                        <span className="truncate text-sm font-medium">{i.title}</span>
                        <SeverityBadge severity={i.severity} />
                      </div>
                      <div className="mt-1 flex items-center justify-between gap-3 text-xs text-ink-3">
                        <span className="truncate">{i.affected_service || 'Unassigned service'} · {timeAgo(i.detected_at)}</span>
                        <IncidentStatusBadge status={i.status} />
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState
                  compact
                  icon={<Siren className="size-5" />}
                  title="No incidents"
                  description={data?.open_incidents === 0 ? 'Nothing needs attention right now.' : undefined}
                />
              )}
            </Card>

            <Card
              title="Recent activity"
              className="xl:col-span-1"
              bodyClassName="p-0"
              actions={
                <Link to="/audit" className="text-xs text-accent hover:text-accent-hover">
                  View audit log
                </Link>
              }
            >
              {initialLoading ? (
                <div className="p-5"><ListSkeleton /></div>
              ) : data?.recent_activity.length ? (
                <ul className="divide-y divide-line">
                  {data.recent_activity.map((a) => (
                    <li key={a.id} className="px-5 py-2.5">
                      <div className="text-[13px] text-ink">{humanizeAction(a.action)}</div>
                      <div className="text-xs text-ink-3">
                        {a.actor_email} · {timeAgo(a.created_at)}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState compact title="No activity recorded yet" />
              )}
            </Card>
          </div>
        </div>
      )}
    </>
  )
}
