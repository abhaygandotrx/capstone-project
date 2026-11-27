import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import type { TokenResponse } from '@/types/api'

/**
 * Tokens live in sessionStorage (cleared when the tab closes). The access token is short-lived;
 * on a 401 we try one silent refresh, then log the user out.
 */
const ACCESS_KEY = 'autoops.access'
const REFRESH_KEY = 'autoops.refresh'

export const tokenStore = {
  get access() {
    return sessionStorage.getItem(ACCESS_KEY)
  },
  get refresh() {
    return sessionStorage.getItem(REFRESH_KEY)
  },
  set(tokens: TokenResponse) {
    sessionStorage.setItem(ACCESS_KEY, tokens.access_token)
    sessionStorage.setItem(REFRESH_KEY, tokens.refresh_token)
  },
  clear() {
    sessionStorage.removeItem(ACCESS_KEY)
    sessionStorage.removeItem(REFRESH_KEY)
  },
}

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api/v1',
  timeout: 20_000,
})

api.interceptors.request.use((config) => {
  const token = tokenStore.access
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let refreshing: Promise<string | null> | null = null
let onSessionExpired: () => void = () => {}

export function setSessionExpiredHandler(fn: () => void) {
  onSessionExpired = fn
}

async function refreshAccessToken(): Promise<string | null> {
  const refresh = tokenStore.refresh
  if (!refresh) return null
  try {
    const { data } = await axios.post<TokenResponse>(`${api.defaults.baseURL}/auth/refresh`, {
      refresh_token: refresh,
    })
    tokenStore.set(data)
    return data.access_token
  } catch {
    return null
  }
}

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined
    const isAuthCall = original?.url?.includes('/auth/login') || original?.url?.includes('/auth/refresh')
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall) {
      original._retried = true
      refreshing ??= refreshAccessToken().finally(() => (refreshing = null))
      const token = await refreshing
      if (token) {
        original.headers.Authorization = `Bearer ${token}`
        return api(original)
      }
      tokenStore.clear()
      onSessionExpired()
    }
    return Promise.reject(error)
  },
)

/** Human-readable message from any API error (never leaks stack traces — the backend doesn't send them). */
export function errorMessage(err: unknown, fallback = 'Something went wrong'): string {
  if (axios.isAxiosError(err)) {
    if (!err.response) return 'Cannot reach the AutoOps API. Check that the backend is running.'
    const data = err.response.data as { detail?: unknown; errors?: { field: string; message: string }[] }
    if (data?.errors?.length) return data.errors.map((e) => (e.field ? `${e.field}: ${e.message}` : e.message)).join('; ')
    if (typeof data?.detail === 'string') return data.detail
    if (err.response.status === 429) return 'Too many requests — please wait a moment.'
    return `${fallback} (HTTP ${err.response.status})`
  }
  return err instanceof Error ? err.message : fallback
}
