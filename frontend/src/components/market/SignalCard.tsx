import { ChevronDown } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useMarket } from '@/context/MarketContext'
import { formatCurrency, formatDate, formatNumber } from '@/lib/format'
import { farmerParams, SEVERITY_STYLES } from '@/lib/signals'
import { cn } from '@/lib/utils'
import type { Language } from '@/i18n'
import type { SignalAlert, SignalMetrics } from '@/types/market'
import { BasisBadge, DataKindBadge, FreshnessBadge } from './HubBits'

const PRICE_KEYS = new Set(['recent_price', 'baseline_price', 'last_price', 'same_season_last_year_price'])

/** Formats one evidence metric with its unit. */
export function formatMetric(key: string, metrics: object, t: (k: string) => string): string {
  const v = (metrics as Record<string, unknown>)[key]
  if (v === null || v === undefined) return '—'
  if (typeof v !== 'number') return String(v)
  if (PRICE_KEYS.has(key)) return `${formatCurrency(v)}/${t('units.qtl')}`
  if (key.endsWith('_pct')) return `${v > 0 && key !== 'volatility_cv_pct' ? '+' : ''}${formatNumber(v, 1)}%`
  if (key.endsWith('_qtl_per_day')) return `${formatNumber(v, 0)} ${t('units.qtlPerDay')}`
  if (key === 'arrival_ratio') return `${formatNumber(v, 2)}×`
  if (key === 'shelf_life_days') return `${formatNumber(v, 0)} ${t('units.days')}`
  return formatNumber(v, 2)
}

/**
 * One supply-demand / price alert: a plain sentence first, then (on demand) what changed,
 * the numbers behind it, the comparison windows, freshness and whether it is observed or estimated.
 */
export function SignalCard({ alert, compact }: { alert: SignalAlert; compact?: boolean }) {
  const { t, i18n } = useTranslation()
  const { cropName } = useMarket()
  const lang = i18n.language as Language
  const m = alert.metrics as SignalMetrics & Record<string, unknown>
  const metrics = { ...m, shelf_life_days: alert.type === 'wastage_risk' ? alert.value : undefined }
  return (
    <article className={cn('rounded-xl border bg-white/85 p-3 text-slate-900', alert.severity === 'high' ? 'border-red-200' : 'border-border')}>
      <div className="flex flex-wrap items-center gap-2">
        <span className={cn('rounded-full border px-2 py-0.5 text-xs font-bold uppercase', SEVERITY_STYLES[alert.severity])}>{t(`severity.${alert.severity}`)}</span>
        <span className="text-sm font-semibold">{t(`signals.types.${alert.type}`)}</span>
        <BasisBadge basis={alert.basis} />
        {!compact && <FreshnessBadge f={alert.freshness} />}
        {!compact && <DataKindBadge kinds={alert.data_kinds} />}
      </div>
      <p className="mt-2 text-base">{t(`signals.farmer.${alert.type}`, farmerParams(alert, cropName))}</p>
      <p className="text-muted-foreground text-xs">
        {alert.market}, {alert.district}, {alert.state} · {alert.variety}
      </p>
      <details className="group mt-2">
        <summary className="text-primary inline-flex cursor-pointer list-none items-center gap-1 text-sm font-semibold">
          {t('signals.why')}
          <ChevronDown className="size-4 transition-transform group-open:rotate-180" aria-hidden />
        </summary>
        <div className="mt-2 flex flex-col gap-2 text-sm">
          <p>{t(`signals.method.${alert.type}`)}</p>
          <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1">
            {alert.evidence.map((k) => (
              <div key={k} className="contents">
                <dt className="text-muted-foreground">{t(`metrics.${k}` as 'metrics.arrival_ratio')}</dt>
                <dd className="text-right font-medium tabular-nums">{formatMetric(k, metrics, t as (k: string) => string)}</dd>
              </div>
            ))}
          </dl>
          <p className="text-muted-foreground text-xs">
            {t('signals.windows', {
              recentFrom: formatDate(m.recent_window[0], lang),
              recentTo: formatDate(m.recent_window[1], lang),
              baseline: m.baseline_window
                ? `${formatDate(m.baseline_window[0], lang)} – ${formatDate(m.baseline_window[1], lang)}`
                : t('signals.noBaseline'),
            })}
            {m.normal_arrivals_basis ? ` · ${t(`signals.normalBasis.${m.normal_arrivals_basis}`)}` : ''}
          </p>
          {alert.basis === 'estimated' && <p className="text-xs text-violet-800">{t('signals.estimatedNote')}</p>}
          {compact && (
            <div className="flex flex-wrap gap-2">
              <FreshnessBadge f={alert.freshness} />
              <DataKindBadge kinds={alert.data_kinds} />
            </div>
          )}
        </div>
      </details>
    </article>
  )
}
