import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { Toaster } from 'sonner'
import { Spinner } from '@/components/ui/primitives'
import { useAuth } from '@/contexts/AuthContext'
import { AppLayout } from '@/layouts/AppLayout'
import { ALL_NAV_ITEMS } from '@/layouts/navigation'
import { AuditLogPage } from '@/pages/AuditLogPage'
import { LoginPage } from '@/pages/LoginPage'
import { OverviewPage } from '@/pages/OverviewPage'
import { PlannedPage } from '@/pages/PlannedPage'
import { SettingsPage } from '@/pages/SettingsPage'
import type { ReactNode } from 'react'

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <Spinner label="Restoring session" />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return children
}

function RequirePermission({ permission, children }: { permission: string; children: ReactNode }) {
  const { can } = useAuth()
  return can(permission) ? children : <Navigate to="/" replace />
}

function NotFound() {
  return (
    <div className="py-24 text-center">
      <p className="text-sm font-medium text-accent">404</p>
      <h1 className="mt-2 text-xl font-semibold">Page not found</h1>
    </div>
  )
}

const IMPLEMENTED = new Set(['/', '/audit', '/settings'])

export default function App() {
  return (
    <>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          element={
            <RequireAuth>
              <AppLayout />
            </RequireAuth>
          }
        >
          <Route index element={<OverviewPage />} />
          <Route
            path="audit"
            element={
              <RequirePermission permission="audit:read">
                <AuditLogPage />
              </RequirePermission>
            }
          />
          <Route path="settings" element={<SettingsPage />} />
          {ALL_NAV_ITEMS.filter((i) => !IMPLEMENTED.has(i.to)).map((item) => (
            <Route key={item.to} path={item.to.slice(1)} element={<PlannedPage item={item} />} />
          ))}
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
      <Toaster
        theme="dark"
        position="bottom-right"
        toastOptions={{ classNames: { toast: '!bg-overlay !border-line !text-ink' } }}
      />
    </>
  )
}
