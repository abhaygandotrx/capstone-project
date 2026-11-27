import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { tokenStore } from '@/services/api'
import { adminUser, makeOverview, mockApi, renderApp } from './helpers'

const tokens = { access_token: 'access-1', refresh_token: 'refresh-1', token_type: 'bearer', expires_in: 1800 }

describe('authentication flow', () => {
  it('redirects unauthenticated users to the login page', async () => {
    mockApi(() => ({ status: 401, data: { detail: 'Not authenticated' } }))
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
  })

  it('signs in, stores tokens and lands on the overview', async () => {
    const calls = mockApi((config) => {
      if (config.url === '/auth/login') return { status: 200, data: tokens }
      if (config.url === '/auth/me') return { status: 200, data: adminUser }
      if (config.url === '/dashboard/overview') return { status: 200, data: makeOverview() }
      if (config.url === '/notifications/unread-count') return { status: 200, data: { count: 0 } }
      return { status: 404, data: {} }
    })
    renderApp('/login')
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'admin@example.com')
    await user.type(screen.getByLabelText('Password'), 'Admin-Passw0rd!')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Overview' })).toBeInTheDocument()
    expect(tokenStore.access).toBe('access-1')
    const meCall = calls.find((c) => c.url === '/auth/me')
    expect(meCall?.headers.Authorization).toBe('Bearer access-1')
    expect(JSON.parse(calls[0]!.data as string)).toEqual({ email: 'admin@example.com', password: 'Admin-Passw0rd!' })
  })

  it('shows the server error message on bad credentials', async () => {
    mockApi(() => ({ status: 401, data: { detail: 'Invalid email or password' } }))
    renderApp('/login')
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'admin@example.com')
    await user.type(screen.getByLabelText('Password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password')
    expect(tokenStore.access).toBeNull()
  })

  it('disables submit until both fields are filled', () => {
    mockApi(() => ({ status: 401, data: {} }))
    renderApp('/login')
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeDisabled()
  })

  it('signs out from the user menu', async () => {
    tokenStore.set(tokens)
    mockApi((config) => {
      if (config.url === '/auth/me') return { status: 200, data: adminUser }
      if (config.url === '/dashboard/overview') return { status: 200, data: makeOverview() }
      return { status: 200, data: { count: 0 } }
    })
    renderApp('/')
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'User menu' }))
    await user.click(screen.getByRole('button', { name: /sign out/i }))
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument())
    expect(tokenStore.access).toBeNull()
  })
})
