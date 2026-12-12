/* eslint-disable react-refresh/only-export-components */
import { createContext, useContext, useEffect, type ReactNode } from 'react'
import { useHealth } from '@/hooks/useHealth'
import type { ApiQueryState } from '@/hooks/useApiQuery'
import type { HealthResponse } from '@/types/api'

const HealthContext = createContext<ApiQueryState<HealthResponse> | null>(null)

/** Runs one shared /health query so the top bar, overview and settings agree. */
export function HealthProvider({ children }: { children: ReactNode }) {
  const health = useHealth()
  const { error, loading, refetch } = health
  // While the server is unreachable (e.g. still starting), keep checking every 4 s.
  useEffect(() => {
    if (!error || loading) return
    const id = window.setTimeout(refetch, 4000)
    return () => window.clearTimeout(id)
  }, [error, loading, refetch])
  return <HealthContext.Provider value={health}>{children}</HealthContext.Provider>
}

export function useHealthContext() {
  const ctx = useContext(HealthContext)
  if (!ctx) throw new Error('useHealthContext must be used inside <HealthProvider>')
  return ctx
}
