import { expect, test, type Page } from '@playwright/test'

const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL ?? 'admin@autoops.example.com'
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD ?? 'ChangeMe!2026'
const SHOTS = '../docs/screenshots'

async function signIn(page: Page) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(ADMIN_EMAIL)
  await page.getByLabel('Password').fill(ADMIN_PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
}

test('login page renders', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/01-login.png` })
})

test('rejects wrong password', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill(ADMIN_EMAIL)
  await page.getByLabel('Password').fill('definitely-wrong')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toContainText('Invalid email or password')
})

test('admin signs in and sees live overview data', async ({ page }) => {
  await signIn(page)
  // Infrastructure metrics must be labelled as not connected (no fake numbers) until Prometheus/K8s exist.
  await expect(page.getByText('Not connected').first()).toBeVisible()
  await expect(page.getByText('Recent activity')).toBeVisible()
  await expect(page.getByText('Auth login').first()).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/02-overview.png`, fullPage: true })
})

test('integration status is checked by the background worker', async ({ page }) => {
  await signIn(page)
  await page.goto('/settings?tab=integrations')
  await expect(page.getByText('PostgreSQL')).toBeVisible()
  await page.getByRole('button', { name: 'Run check in worker' }).click()
  await expect(page.getByText('Succeeded')).toBeVisible({ timeout: 15_000 })
  await page.screenshot({ path: `${SHOTS}/03-integrations.png`, fullPage: true })
})

test('audit log records the sign-in', async ({ page }) => {
  await signIn(page)
  await page.getByRole('navigation', { name: 'Main' }).getByText('Audit Log').click()
  await expect(page.getByRole('heading', { name: 'Audit log' })).toBeVisible()
  await expect(page.getByRole('cell', { name: /auth\.login/ }).first()).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/04-audit-log.png`, fullPage: true })
})

test('user management and planned modules', async ({ page }) => {
  await signIn(page)
  await page.goto('/settings?tab=users')
  await expect(page.getByRole('button', { name: /invite user/i })).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/05-users.png`, fullPage: true })
  await page.goto('/incidents')
  await expect(page.getByText('Delivered in Phase 6')).toBeVisible()
})
