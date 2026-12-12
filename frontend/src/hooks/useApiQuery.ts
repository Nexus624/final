import { useCallback, useEffect, useLayoutEffect, useRef, useState, type DependencyList } from 'react'
import { describeError, type ApiErrorInfo } from '@/lib/api'

export interface ApiQueryState<T> {
  data: T | null
  error: ApiErrorInfo | null
  loading: boolean
  refetch: () => void
}

/**
 * Data-fetching hook with loading / error / refetch states.
 * Re-runs when `deps` change. Pass `null` as the fetcher to skip (e.g. no dataset yet).
 * Responses from superseded requests are ignored so rapid changes cannot race.
 */
export function useApiQuery<T>(fetcher: (() => Promise<T>) | null, deps: DependencyList = []): ApiQueryState<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<ApiErrorInfo | null>(null)
  const [loading, setLoading] = useState(fetcher !== null)
  const [nonce, setNonce] = useState(0)
  const requestId = useRef(0)
  const fetcherRef = useRef(fetcher)
  // Keep the latest fetcher without re-running the request on every render.
  useLayoutEffect(() => {
    fetcherRef.current = fetcher
  })
  const enabled = fetcher !== null

  useEffect(() => {
    const id = ++requestId.current
    const fn = fetcherRef.current
    if (!fn) {
      setLoading(false)
      return
    }
    setLoading(true)
    fn()
      .then((result) => {
        if (id !== requestId.current) return
        setData(result)
        setError(null)
      })
      .catch((err: unknown) => {
        if (id !== requestId.current) return
        setData(null)
        setError(describeError(err))
      })
      .finally(() => {
        if (id === requestId.current) setLoading(false)
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nonce, enabled, ...deps])

  const refetch = useCallback(() => setNonce((n) => n + 1), [])
  return { data, error, loading, refetch }
}
