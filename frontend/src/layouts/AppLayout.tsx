import { clsx } from 'clsx'
import { Bell, ChevronDown, LogOut, Menu, User as UserIcon, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '@/contexts/AuthContext'
import { useApi } from '@/hooks/useApi'
import { platformApi } from '@/services/endpoints'
import { initials, timeAgo } from '@/utils/format'
import { NAV_SECTIONS } from './navigation'

function Logo() {
  return (
    <div className="flex items-center gap-2.5 px-2">
      <div className="flex size-7 items-center justify-center rounded-lg bg-gradient-to-br from-[#338ced] to-[#1757ac] text-sm font-bold text-white shadow-[0_0_0_1px_rgba(255,255,255,0.1)_inset]">
        A
      </div>
      <div className="leading-tight">
        <div className="text-sm font-semibold tracking-tight text-ink">AutoOps AI</div>
        <div className="text-[10px] font-medium tracking-wide text-ink-3 uppercase">Self-healing DevOps</div>
      </div>
    </div>
  )
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { can } = useAuth()
  return (
    <nav className="flex h-full flex-col gap-6 overflow-y-auto px-3 py-4" aria-label="Main">
      <Logo />
      {NAV_SECTIONS.map((section) => (
        <div key={section.title}>
          <div className="mb-1 px-2 text-[10px] font-semibold tracking-wider text-ink-3 uppercase">{section.title}</div>
          <ul className="space-y-0.5">
            {section.items
              .filter((item) => !item.permission || can(item.permission))
              .map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.to === '/'}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      clsx(
                        'group flex items-center gap-2.5 rounded-lg px-2 py-1.5 text-[13px] font-medium transition-colors',
                        isActive ? 'bg-accent-soft text-ink' : 'text-ink-2 hover:bg-raised hover:text-ink',
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <item.icon
                          className={clsx('size-4', isActive ? 'text-accent' : 'text-ink-3 group-hover:text-ink-2')}
                          aria-hidden
                        />
                        <span className="flex-1">{item.label}</span>
                        {item.phase > 1 && (
                          <span className="rounded px-1 text-[9px] font-semibold text-ink-3 ring-1 ring-line">
                            P{item.phase}
                          </span>
                        )}
                      </>
                    )}
                  </NavLink>
                </li>
              ))}
          </ul>
        </div>
      ))}
      <div className="mt-auto rounded-lg border border-line bg-raised/50 px-3 py-2.5 text-[11px] text-ink-3">
        Items marked <span className="font-semibold text-ink-2">P#</span> are delivered in that implementation phase.
      </div>
    </nav>
  )
}

function useClickOutside(ref: React.RefObject<HTMLElement | null>, onOutside: () => void) {
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onOutside()
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [ref, onOutside])
}

function NotificationsMenu() {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useClickOutside(ref, () => setOpen(false))
  const count = useApi(platformApi.unreadCount, [], 30_000)
  const list = useApi(() => (open ? platformApi.notifications() : Promise.resolve(null)), [open])

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen(!open)}
        className="relative rounded-lg p-2 text-ink-2 hover:bg-raised hover:text-ink"
        aria-label={`Notifications${count.data ? ` (${count.data} unread)` : ''}`}
      >
        <Bell className="size-[18px]" />
        {!!count.data && (
          <span className="absolute top-1 right-1 flex min-w-4 items-center justify-center rounded-full bg-critical px-1 text-[10px] leading-4 font-semibold text-white">
            {count.data > 9 ? '9+' : count.data}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-80 rounded-xl border border-line bg-surface shadow-[var(--shadow-pop)]">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <span className="text-sm font-semibold">Notifications</span>
            {!!count.data && (
              <button
                className="text-xs text-accent hover:text-accent-hover"
                onClick={async () => {
                  await platformApi.markAllRead()
                  await Promise.all([count.reload(), list.reload()])
                }}
              >
                Mark all read
              </button>
            )}
          </div>
          <div className="max-h-96 overflow-y-auto">
            {list.data?.items.length ? (
              list.data.items.map((n) => (
                <div key={n.id} className={clsx('border-b border-line px-4 py-2.5 last:border-0', !n.read_at && 'bg-accent-soft/40')}>
                  <div className="text-[13px] font-medium text-ink">{n.title}</div>
                  {n.message && <div className="mt-0.5 text-xs text-ink-2">{n.message}</div>}
                  <div className="mt-1 text-[11px] text-ink-3">{timeAgo(n.created_at)}</div>
                </div>
              ))
            ) : (
              <div className="px-4 py-8 text-center text-xs text-ink-3">
                {list.loading ? 'Loading…' : 'No notifications yet. Deployment, incident and recovery events will appear here.'}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

function UserMenu() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useClickOutside(ref, () => setOpen(false))
  if (!user) return null
  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 rounded-lg py-1 pr-2 pl-1 hover:bg-raised"
        aria-label="User menu"
      >
        <span className="flex size-7 items-center justify-center rounded-full bg-[#1757ac] text-[11px] font-semibold text-white">
          {initials(user.full_name, user.email)}
        </span>
        <span className="hidden text-left leading-tight sm:block">
          <span className="block text-xs font-medium text-ink">{user.full_name || user.email}</span>
          <span className="block text-[10px] text-ink-3 capitalize">{user.role}</span>
        </span>
        <ChevronDown className="size-3.5 text-ink-3" />
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-56 rounded-xl border border-line bg-surface p-1 shadow-[var(--shadow-pop)]">
          <div className="border-b border-line px-3 py-2 text-xs text-ink-2">{user.email}</div>
          <button
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-ink-2 hover:bg-raised hover:text-ink"
            onClick={() => {
              setOpen(false)
              navigate('/settings')
            }}
          >
            <UserIcon className="size-4" /> Profile & settings
          </button>
          <button
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-ink-2 hover:bg-raised hover:text-ink"
            onClick={logout}
          >
            <LogOut className="size-4" /> Sign out
          </button>
        </div>
      )}
    </div>
  )
}

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()
  useEffect(() => setMobileOpen(false), [location.pathname])

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 border-r border-line bg-surface lg:block">
        <div className="sticky top-0 h-screen">
          <Sidebar />
        </div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/60" onClick={() => setMobileOpen(false)} />
          <aside className="relative h-full w-64 border-r border-line bg-surface">
            <button
              className="absolute top-4 right-3 rounded-md p-1 text-ink-3 hover:text-ink"
              onClick={() => setMobileOpen(false)}
              aria-label="Close menu"
            >
              <X className="size-4" />
            </button>
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-line bg-canvas/80 px-4 backdrop-blur-md lg:px-8">
          <button
            className="rounded-lg p-2 text-ink-2 hover:bg-raised lg:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label="Open menu"
          >
            <Menu className="size-5" />
          </button>
          <div className="flex-1" />
          <NotificationsMenu />
          <div className="h-6 w-px bg-line" />
          <UserMenu />
        </header>
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
