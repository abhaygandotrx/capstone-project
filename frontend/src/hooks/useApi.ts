import { useCallback, useEffect, useRef, useState } from 'react'
import { errorMessage } from '@/services/api'

interface ApiState<T> {
  data: T | null
  error: string | null
  loading: boolean
  /** True only for the very first load — later refreshes keep showing stale data. */
  initialLoading: boolean
  reload: () => Promise<void>
}

/**
 * Fetch data with loading / error state. Optionally re-polls every `pollMs`.
 * `deps` re-trigger the fetch (e.g. filters, page number).
 */
export function useApi<T>(fetcher: () => Promise<T>, deps: unknown[] = [], pollMs?: number): ApiState<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher
  const mounted = useRef(true)

  const reload = useCallback(async () => {
    setLoading(true)
    try {
      const result = await fetcherRef.current()
      if (mounted.current) {
        setData(result)
        setError(null)
      }
    } catch (err) {
      if (mounted.current) setError(errorMessage(err))
    } finally {
      if (mounted.current) setLoading(false)
    }
  }, [])

  useEffect(() => {
    mounted.current = true
    void reload()
    return () => {
      mounted.current = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  useEffect(() => {
    if (!pollMs) return
    const id = window.setInterval(() => {
      if (document.visibilityState === 'visible') void reload()
    }, pollMs)
    return () => window.clearInterval(id)
  }, [pollMs, reload])

  return { data, error, loading, initialLoading: loading && data === null && error === null, reload }
}
