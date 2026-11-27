import { Construction } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/components/ui/primitives'
import type { NavItem } from '@/layouts/navigation'

/**
 * Shown for modules that are not implemented yet. Deliberately shows NO mock data —
 * the project rules forbid presenting fake metrics as if they were live.
 */
export function PlannedPage({ item }: { item: NavItem }) {
  return (
    <>
      <PageHeader title={item.label} />
      <div className="card flex flex-col items-center px-6 py-16 text-center">
        <div className="mb-4 flex size-12 items-center justify-center rounded-xl border border-line bg-raised">
          <item.icon className="size-5 text-accent" aria-hidden />
        </div>
        <span className="mb-3 inline-flex items-center gap-1.5 rounded-full border border-line px-2.5 py-0.5 text-xs text-ink-2">
          <Construction className="size-3.5" aria-hidden /> Delivered in Phase {item.phase}
        </span>
        <h2 className="text-lg font-semibold">This module isn’t built yet</h2>
        <p className="mt-2 max-w-lg text-sm text-ink-2">{item.summary}</p>
        <p className="mt-4 max-w-lg text-xs text-ink-3">
          No placeholder data is shown here: this page will display live data from its integration once implemented.
        </p>
        <Link to="/" className="mt-6 text-sm text-accent hover:text-accent-hover">
          Back to overview
        </Link>
      </div>
    </>
  )
}
