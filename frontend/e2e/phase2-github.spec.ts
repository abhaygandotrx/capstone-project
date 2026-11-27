import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

/**
 * GitHub integration through the real UI, real backend and the real GitHub API (public repository,
 * no token needed). Requires internet access from the backend container.
 */
const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL ?? 'admin@autoops.example.com'
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD ?? 'ChangeMe!2026'
const REPO = 'octocat/Spoon-Knife'
const APP = 'spoon-knife'
const SHOTS = '../docs/screenshots'

async function apiToken(request: APIRequestContext) {
  const res = await request.post('/api/v1/auth/login', { data: { email: ADMIN_EMAIL, password: ADMIN_PASSWORD } })
  return (await res.json()).access_token as string
}

async function cleanup(request: APIRequestContext) {
  const headers = { Authorization: `Bearer ${await apiToken(request)}` }
  for (const a of (await (await request.get(`/api/v1/applications?q=${APP}`, { headers })).json()).items ?? [])
    await request.delete(`/api/v1/applications/${a.id}`, { headers })
  for (const r of await (await request.get('/api/v1/repositories', { headers })).json())
    if (r.full_name.toLowerCase() === REPO.toLowerCase()) await request.delete(`/api/v1/repositories/${r.id}`, { headers })
}

async function signIn(page: Page) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(ADMIN_EMAIL)
  await page.getByLabel('Password').fill(ADMIN_PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
}

test.describe.configure({ mode: 'serial' })

test('connect a GitHub repository and register an application', async ({ page, request }) => {
  await cleanup(request)
  await signIn(page)

  await page.getByRole('navigation', { name: 'Main' }).getByText('Repositories').click()
  await page.getByRole('button', { name: /connect repository/i }).first().click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Repository', { exact: true }).fill(`https://github.com/${REPO}`)
  await dialog.getByRole('button', { name: 'Connect' }).click()

  // Webhook secret is shown exactly once.
  await expect(page.getByRole('dialog', { name: /Spoon-Knife connected/ })).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText(/will not be shown/)).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/06-webhook-secret.png` })
  await page.getByRole('button', { name: /saved the secret/i }).click()

  // Repository page shows live commit history from GitHub.
  await expect(page.getByRole('heading', { name: REPO })).toBeVisible()
  await expect(page.getByText('latest', { exact: true })).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText('Awaiting first delivery')).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/07-repository.png`, fullPage: true })

  // Register an application on that repository.
  await page.getByRole('navigation', { name: 'Main' }).getByText('Applications').click()
  await page.getByRole('button', { name: /register application/i }).first().click()
  const reg = page.getByRole('dialog')
  await reg.getByLabel('Name (slug)').fill(APP)
  await reg.getByLabel('Display name').fill('Spoon Knife')
  await reg.getByRole('combobox', { name: 'Repository' }).selectOption({ label: REPO })
  await expect(reg.getByRole('combobox', { name: 'Deployment branch' })).toHaveValue('main')
  await reg.getByRole('combobox', { name: 'Production strategy' }).selectOption('canary')
  await reg.getByRole('button', { name: 'Register' }).click()

  await expect(page.getByRole('heading', { name: 'Spoon Knife' })).toBeVisible()
  await expect(page.getByRole('cell', { name: 'spoon-knife-dev' })).toBeVisible()
  await expect(page.getByRole('cell', { name: 'Canary' })).toBeVisible()
  await expect(page.getByText('latest', { exact: true })).toBeVisible({ timeout: 20_000 })
  await page.screenshot({ path: `${SHOTS}/08-application.png`, fullPage: true })

  await page.getByRole('navigation', { name: 'Main' }).getByText('Applications').click()
  await expect(page.getByRole('link', { name: 'Spoon Knife' })).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/09-applications.png` })
})

test('deleting an application requires typing its name', async ({ page }) => {
  await signIn(page)
  await page.goto('/applications')
  await page.getByRole('link', { name: 'Spoon Knife' }).click()
  await page.getByRole('button', { name: 'Delete application' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('button', { name: 'Delete application' })).toBeDisabled()
  await dialog.getByRole('textbox').fill(APP)
  await dialog.getByRole('button', { name: 'Delete application' }).click()
  await expect(page.getByRole('heading', { name: 'Applications' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Spoon Knife' })).toHaveCount(0)
})
