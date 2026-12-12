import { useTranslation } from 'react-i18next'
import { cn } from '@/lib/utils'
import type { MarketStatus } from '@/types/analytics'

const STATUS: Record<MarketStatus, string> = {
  surplus: 'bg-red-100 text-red-800 ring-red-200',
  shortage: 'bg-amber-100 text-amber-900 ring-amber-200',
  balanced: 'bg-emerald-100 text-emerald-800 ring-emerald-200',
  unknown: 'bg-slate-100 text-slate-700 ring-slate-200',
}


export function StatusBadge({ status }: { status: MarketStatus }) {
  const { t } = useTranslation()
  return (
    <span className={cn('inline-flex rounded-full px-2.5 py-0.5 text-sm font-semibold whitespace-nowrap ring-1', STATUS[status])}>
      {t(`marketStatus.${status}`)}
    </span>
  )
}
