import { useTranslation } from 'react-i18next'
import { cn } from '@/lib/utils'
import { useHealthContext } from '@/components/layout/HealthContext'

/** Compact live indicator of backend connectivity (driven by the real /health call). */
export function ApiStatusIndicator({ className, compact = false }: { className?: string; compact?: boolean }) {
  const { t } = useTranslation()
  const { data, error, loading } = useHealthContext()
  const state = loading ? 'checking' : error ? 'offline' : data?.status === 'ok' ? 'online' : 'degraded'
  const label = t(
    ({ checking: 'status.apiChecking', offline: 'status.apiOffline', online: 'status.apiOnline', degraded: 'status.apiDegraded' } as const)[
      state
    ],
  )
  const dot = {
    checking: 'bg-slate-300 animate-pulse',
    offline: 'bg-red-400',
    online: 'bg-emerald-400 shadow-[0_0_0_3px_rgb(52_211_153/0.25)]',
    degraded: 'bg-amber-400',
  }[state]
  return (
    <span className={cn('inline-flex items-center gap-2 text-sm font-medium text-slate-700', className)} title={label}>
      <span className={cn('size-2.5 shrink-0 rounded-full', dot)} aria-hidden />
      <span className={compact ? 'sr-only' : undefined}>{label}</span>
    </span>
  )
}
