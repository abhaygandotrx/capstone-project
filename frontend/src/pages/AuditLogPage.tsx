import { ChevronLeft, ChevronRight, FileClock, Search } from 'lucide-react'
import { Fragment, useEffect, useState } from 'react'
import { Badge } from '@/components/ui/Badge'
import { Button, Card, EmptyState, ErrorState, PageHeader, Spinner } from '@/components/ui/primitives'
import { useApi } from '@/hooks/useApi'
import { platformApi } from '@/services/endpoints'
import { formatDateTime, humanizeAction } from '@/utils/format'

const PAGE_SIZE = 25

function useDebounced<T>(value: T, ms = 350): T {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return v
}

export function AuditLogPage() {
  const [page, setPage] = useState(1)
  const [action, setAction] = useState('')
  const [actor, setActor] = useState('')
  const [expanded, setExpanded] = useState<string | null>(null)
  const dAction = useDebounced(action)
  const dActor = useDebounced(actor)

  useEffect(() => setPage(1), [dAction, dActor])

  const { data, error, initialLoading, reload } = useApi(
    () =>
      platformApi.auditLogs({ page, size: PAGE_SIZE, action: dAction || undefined, actor: dActor || undefined }),
    [page, dAction, dActor],
  )
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1

  return (
    <>
      <PageHeader
        title="Audit log"
        description="Immutable record of authentication events and every state-changing operation."
      />
      <Card bodyClassName="p-0">
        <div className="flex flex-wrap gap-3 border-b border-line p-4">
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-ink-3" />
            <input
              className="input pl-9"
              placeholder="Action prefix, e.g. user. or auth."
              value={action}
              onChange={(e) => setAction(e.target.value)}
              aria-label="Filter by action"
            />
          </div>
          <input
            className="input w-full sm:w-64"
            placeholder="Actor email contains…"
            value={actor}
            onChange={(e) => setActor(e.target.value)}
            aria-label="Filter by actor"
          />
        </div>

        {initialLoading ? (
          <Spinner label="Loading audit log" />
        ) : error ? (
          <ErrorState message={error} onRetry={reload} />
        ) : !data?.items.length ? (
          <EmptyState icon={<FileClock className="size-5" />} title="No matching audit entries" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-xs text-ink-2">
                <tr className="border-b border-line">
                  <th className="px-4 py-2.5 text-left font-medium">Time</th>
                  <th className="px-4 py-2.5 text-left font-medium">Action</th>
                  <th className="px-4 py-2.5 text-left font-medium">Actor</th>
                  <th className="px-4 py-2.5 text-left font-medium">Resource</th>
                  <th className="px-4 py-2.5 text-left font-medium">Outcome</th>
                  <th className="px-4 py-2.5 text-left font-medium">Source IP</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((row) => (
                  <Fragment key={row.id}>
                    <tr
                      className="cursor-pointer border-b border-line hover:bg-raised/60"
                      onClick={() => setExpanded(expanded === row.id ? null : row.id)}
                    >
                      <td className="tabular px-4 py-2.5 whitespace-nowrap text-ink-2">{formatDateTime(row.created_at)}</td>
                      <td className="px-4 py-2.5">
                        <div className="text-ink">{humanizeAction(row.action)}</div>
                        <div className="font-mono text-[11px] text-ink-3">{row.action}</div>
                      </td>
                      <td className="px-4 py-2.5 text-ink-2">{row.actor_email}</td>
                      <td className="px-4 py-2.5 text-ink-2">
                        {row.resource_type || '—'}
                        {row.resource_id && (
                          <span className="ml-1 font-mono text-[11px] text-ink-3">{row.resource_id.slice(0, 8)}</span>
                        )}
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge tone={row.outcome === 'success' ? 'good' : 'critical'}>{row.outcome}</Badge>
                      </td>
                      <td className="px-4 py-2.5 font-mono text-xs text-ink-3">{row.ip_address ?? '—'}</td>
                    </tr>
                    {expanded === row.id && (
                      <tr className="border-b border-line bg-canvas/60">
                        <td colSpan={6} className="px-4 py-3">
                          <pre className="overflow-x-auto font-mono text-xs text-ink-2">
                            {JSON.stringify({ request_id: row.request_id, ...row.details }, null, 2)}
                          </pre>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {data && data.total > 0 && (
          <div className="flex items-center justify-between border-t border-line px-4 py-3 text-xs text-ink-2">
            <span>
              {data.total} entries · page {page} of {pages}
            </span>
            <div className="flex gap-2">
              <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Previous page">
                <ChevronLeft className="size-4" />
              </Button>
              <Button size="sm" variant="ghost" disabled={page >= pages} onClick={() => setPage(page + 1)} aria-label="Next page">
                <ChevronRight className="size-4" />
              </Button>
            </div>
          </div>
        )}
      </Card>
    </>
  )
}
