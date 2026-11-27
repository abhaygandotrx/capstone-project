import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { tokenStore } from '@/services/api'
import type { User } from '@/types/api'
import { adminUser, mockApi, renderApp } from './helpers'

describe('user management', () => {
  it('creates a user with the chosen role', async () => {
    tokenStore.set({ access_token: 'a', refresh_token: 'r', token_type: 'bearer', expires_in: 1800 })
    const users: User[] = [adminUser]
    const calls = mockApi((config) => {
      if (config.url === '/auth/me') return { status: 200, data: adminUser }
      if (config.url === '/users' && config.method === 'get')
        return { status: 200, data: { items: users, total: users.length, page: 1, size: 50 } }
      if (config.url === '/users' && config.method === 'post') {
        const body = JSON.parse(config.data as string)
        const created: User = { ...adminUser, id: 'u2', email: body.email, full_name: body.full_name, role: body.role }
        users.push(created)
        return { status: 201, data: created }
      }
      return { status: 200, data: { count: 0 } }
    })
    renderApp('/settings?tab=users')
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: /invite user/i }))
    const dialog = screen.getByRole('dialog')
    await user.type(within(dialog).getByLabelText('Email'), 'dev@example.com')
    await user.type(within(dialog).getByLabelText('Initial password'), 'Dev-Passw0rd!')
    await user.click(within(dialog).getByLabelText(/Developer/))
    await user.click(within(dialog).getByRole('button', { name: 'Create user' }))

    expect(await screen.findByText('dev@example.com')).toBeInTheDocument()
    const post = calls.find((c) => c.method === 'post' && c.url === '/users')
    expect(JSON.parse(post!.data as string)).toMatchObject({ email: 'dev@example.com', role: 'developer' })
  })

  it('requires typing the email before deleting a user', async () => {
    tokenStore.set({ access_token: 'a', refresh_token: 'r', token_type: 'bearer', expires_in: 1800 })
    const victim: User = { ...adminUser, id: 'u3', email: 'old@example.com', role: 'viewer' }
    const calls = mockApi((config) => {
      if (config.url === '/auth/me') return { status: 200, data: adminUser }
      if (config.url === '/users') return { status: 200, data: { items: [adminUser, victim], total: 2, page: 1, size: 50 } }
      if (config.method === 'delete') return { status: 204, data: null }
      return { status: 200, data: { count: 0 } }
    })
    renderApp('/settings?tab=users')
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Delete old@example.com' }))
    const dialog = screen.getByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'Delete user' })
    expect(confirm).toBeDisabled()
    await user.type(within(dialog).getByRole('textbox'), 'old@example.com')
    expect(confirm).toBeEnabled()
    await user.click(confirm)
    expect(calls.some((c) => c.method === 'delete' && c.url === '/users/u3')).toBe(true)
  })
})
