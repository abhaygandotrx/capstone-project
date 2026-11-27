import { BarChart3, Table2 } from 'lucide-react'
import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { EmptyState } from '@/components/ui/primitives'
import { shortDate } from '@/utils/format'

export interface Series {
  key: string
  label: string
  color: string
}

const SURFACE = '#12151b'
const GRID = '#262b33'
const AXIS_INK = '#9aa1ad'

interface TooltipPayload {
  dataKey: string
  value: number
  color: string
}

function ChartTooltip({
  active,
  label,
  payload,
  series,
}: {
  active?: boolean
  label?: string
  payload?: TooltipPayload[]
  series: Series[]
}) {
  if (!active || !payload?.length || !label) return null
  const total = payload.reduce((s, p) => s + (p.value ?? 0), 0)
  return (
    <div className="rounded-lg border border-line bg-overlay px-3 py-2 text-xs shadow-[var(--shadow-pop)]">
      <div className="mb-1.5 font-medium text-ink">{shortDate(label)}</div>
      {[...series].reverse().map((s) => {
        const v = payload.find((p) => p.dataKey === s.key)?.value ?? 0
        return (
          <div key={s.key} className="flex items-center justify-between gap-6 py-0.5">
            <span className="flex items-center gap-1.5 text-ink-2">
              <span className="size-2 rounded-sm" style={{ background: s.color }} />
              {s.label}
            </span>
            <span className="tabular font-medium text-ink">{v}</span>
          </div>
        )
      })}
      <div className="mt-1 flex justify-between border-t border-line pt-1 text-ink-2">
        <span>Total</span>
        <span className="tabular font-medium text-ink">{total}</span>
      </div>
    </div>
  )
}

/**
 * Daily stacked bars with a legend, hover tooltip and a table view (identity is never color-alone).
 */
export function StackedDailyChart<T extends { date: string }>({
  data,
  series,
  emptyTitle,
  emptyDescription,
  height = 220,
}: {
  data: T[]
  series: Series[]
  emptyTitle: string
  emptyDescription: string
  height?: number
}) {
  const [view, setView] = useState<'chart' | 'table'>('chart')
  const value = (row: T, key: string) => Number((row as Record<string, unknown>)[key] ?? 0)
  const total = data.reduce((sum, row) => sum + series.reduce((s, ser) => s + value(row, ser.key), 0), 0)

  if (total === 0) {
    return <EmptyState compact title={emptyTitle} description={emptyDescription} icon={<BarChart3 className="size-5" />} />
  }

  return (
    <div>
      <div className="mb-3 flex items-center justify-between gap-3">
        <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-2" aria-label="Legend">
          {series.map((s) => (
            <li key={s.key} className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-sm" style={{ background: s.color }} aria-hidden />
              {s.label}
            </li>
          ))}
        </ul>
        <button
          onClick={() => setView(view === 'chart' ? 'table' : 'chart')}
          className="flex items-center gap-1 rounded-md px-2 py-1 text-xs text-ink-3 hover:bg-raised hover:text-ink"
        >
          {view === 'chart' ? <Table2 className="size-3.5" /> : <BarChart3 className="size-3.5" />}
          {view === 'chart' ? 'Table' : 'Chart'}
        </button>
      </div>

      {view === 'chart' ? (
        <div style={{ height }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: -20 }} barCategoryGap="28%">
              <CartesianGrid vertical={false} stroke={GRID} strokeWidth={1} />
              <XAxis
                dataKey="date"
                tickFormatter={shortDate}
                tick={{ fill: AXIS_INK, fontSize: 11 }}
                axisLine={{ stroke: '#3a404a' }}
                tickLine={false}
                interval="preserveStartEnd"
                minTickGap={24}
              />
              <YAxis
                allowDecimals={false}
                tick={{ fill: AXIS_INK, fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                width={44}
              />
              <Tooltip
                cursor={{ fill: 'rgba(255,255,255,0.04)' }}
                content={<ChartTooltip series={series} />}
                isAnimationActive={false}
              />
              {series.map((s, i) => (
                <Bar
                  key={s.key}
                  dataKey={s.key}
                  stackId="stack"
                  fill={s.color}
                  stroke={SURFACE}
                  strokeWidth={1}
                  radius={i === series.length - 1 ? [4, 4, 0, 0] : 0}
                  maxBarSize={22}
                  isAnimationActive={false}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="max-h-[260px] overflow-auto rounded-lg border border-line">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-raised text-ink-2">
              <tr>
                <th className="px-3 py-2 text-left font-medium">Date</th>
                {series.map((s) => (
                  <th key={s.key} className="px-3 py-2 text-right font-medium">
                    {s.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="tabular">
              {data.map((row) => (
                <tr key={row.date} className="border-t border-line">
                  <td className="px-3 py-1.5 text-ink-2">{shortDate(row.date)}</td>
                  {series.map((s) => (
                    <td key={s.key} className="px-3 py-1.5 text-right text-ink">
                      {value(row, s.key)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
