import { createPortal } from 'react-dom'
import { useTranslation } from 'react-i18next'
import { useMarket } from '@/context/MarketContext'
import { formatCurrency, formatDate, formatNumber } from '@/lib/format'
import { farmerParams } from '@/lib/signals'
import type { Language } from '@/i18n'
import type { PriceRow, PricesResult, SignalAlert } from '@/types/market'

type StateRow = NonNullable<PricesResult['by_state']>[number]

/**
 * The document that is printed / saved as PDF from the Reports page. It is a separate, quiet layout
 * (white page, hairlines, one accent colour) rather than a print of the screen. Hidden on screen;
 * while it is on the page, printing hides the app and shows only this.
 */
export function PrintReport({
  cropId,
  areaName,
  data,
  mandis,
  stats,
  alerts,
}: {
  cropId: string
  areaName: string
  data: PricesResult
  mandis: PriceRow[]
  stats: { avg: number; hi: PriceRow; lo: PriceRow }
  alerts: SignalAlert[] | null
}) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const { cropName } = useMarket()
  const crop = cropName(cropId)
  const today = formatDate(new Date().toISOString().slice(0, 10), lang)
  const sources = (data.summary.sources ?? []).map((s) => t(`sources.names.${s}` as 'sources.names.ogd', { defaultValue: s })).join(', ')
  const synthetic = (data.summary.data_kinds ?? []).includes('synthetic')

  return createPortal(
    <div className="print-report" aria-hidden>
      <header className="pr-head">
        <div className="pr-brand">
          <span className="pr-mark" />
          Agri Intelligence
        </div>
        <div className="pr-meta">{today}</div>
      </header>

      <p className="pr-kicker">{t('reports.printDoc.kicker')}</p>
      <h1 className="pr-title">{crop}</h1>
      <p className="pr-sub">
        {areaName}
        {data.summary.latest_date ? ` · ${t('common.reportedOn', { date: formatDate(data.summary.latest_date, lang) })}` : ''}
      </p>
      {synthetic && <p className="pr-warn">{t('reports.printDoc.synthetic')}</p>}

      <div className="pr-kpis">
        <Kpi label={t('reports.mandis')} value={formatNumber(mandis.length, 0)} />
        <Kpi label={t('reports.average')} value={formatCurrency(stats.avg)} note={t('reports.printDoc.perQtl')} />
        <Kpi label={t('reports.highest')} value={formatCurrency(stats.hi.modal_price)} note={`${stats.hi.market}, ${stats.hi.state}`} accent />
        <Kpi label={t('reports.lowest')} value={formatCurrency(stats.lo.modal_price)} note={`${stats.lo.market}, ${stats.lo.state}`} />
      </div>

      {data.by_state && data.by_state.length > 1 && (
        <section className="pr-block">
          <h2 className="pr-h2">{t('mandi.byState.title', { crop })}</h2>
          <DotRange rows={data.by_state.slice(0, 18)} />
          <p className="pr-note">{t('reports.printDoc.chartNote')}</p>
        </section>
      )}

      <section className="pr-block">
        <h2 className="pr-h2">{t('reports.printDoc.table')}</h2>
        <table className="pr-table">
          <thead>
            <tr>
              <th>{t('location.mandi')}</th>
              <th>{t('filters.variety')}</th>
              <th className="n">{t('mandi.table.min')}</th>
              <th className="n">{t('mandi.table.max')}</th>
              <th className="n">{t('mandi.table.modal')}</th>
              <th className="n">{t('mandi.table.date')}</th>
            </tr>
          </thead>
          <tbody>
            {mandis.slice(0, 200).map((r) => (
              <tr key={r.market_key}>
                <td>
                  <strong>{r.market}</strong>
                  <span className="pr-muted">
                    {' '}
                    · {r.district}, {r.state}
                  </span>
                </td>
                <td>{r.variety}</td>
                <td className="n">{r.min_price !== null ? formatCurrency(r.min_price) : '—'}</td>
                <td className="n">{r.max_price !== null ? formatCurrency(r.max_price) : '—'}</td>
                <td className="n strong">
                  {formatCurrency(r.modal_price)}
                  {r.price_flag && <span className="pr-flag"> *</span>}
                </td>
                <td className="n">{formatDate(r.date, lang)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="pr-note">
          {t('mandi.table.units')} {mandis.some((m) => m.price_flag) ? t('reports.printDoc.flagNote') : ''}
          {mandis.length > 200 ? ` ${t('mandi.table.truncated', { shown: 200, total: mandis.length })}` : ''}
        </p>
      </section>

      {alerts && (
        <section className="pr-block">
          <h2 className="pr-h2">{t('reports.alerts')}</h2>
          {alerts.length ? (
            <ul className="pr-alerts">
              {alerts.slice(0, 8).map((a) => (
                <li key={a.id}>
                  <span className={`pr-sev pr-sev-${a.severity}`}>{t(`severity.${a.severity}`)}</span>
                  <span>
                    <strong>{t(`signals.types.${a.type}`)}</strong> — {t(`signals.farmer.${a.type}`, farmerParams(a, cropName))}
                    <span className="pr-muted">
                      {' '}
                      ({a.market}, {a.state})
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="pr-note">{t('reports.noAlerts')}</p>
          )}
        </section>
      )}

      <footer className="pr-foot">
        {sources ? `${t('common.source')}: ${sources}. ` : ''}
        {t('reports.printDoc.footer')}
      </footer>
    </div>,
    document.body,
  )
}

function Kpi({ label, value, note, accent }: { label: string; value: string; note?: string; accent?: boolean }) {
  return (
    <div className={accent ? 'pr-kpi pr-kpi-accent' : 'pr-kpi'}>
      <div className="pr-kpi-label">{label}</div>
      <div className="pr-kpi-value">{value}</div>
      {note && <div className="pr-kpi-note">{note}</div>}
    </div>
  )
}

/** Minimal state chart for paper: a hairline from lowest to highest mandi price and a dot at the median. */
function DotRange({ rows }: { rows: StateRow[] }) {
  const { t } = useTranslation()
  const W = 680
  const LABEL = 150
  const VALUE = 70
  const ROW = 20
  const plotW = W - LABEL - VALUE
  const max = Math.max(1, ...rows.map((r) => r.max_price ?? r.median_price ?? 0))
  const step = niceStep(max / 4)
  const top = Math.ceil(max / step) * step
  const x = (v: number) => LABEL + (v / top) * plotW
  const H = rows.length * ROW + 24
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step)
  return (
    <svg className="pr-chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t('mandi.byState.subtitle')}>
      {ticks.map((v) => (
        <g key={v}>
          <line x1={x(v)} x2={x(v)} y1={4} y2={H - 18} stroke="#eef2f0" />
          <text x={x(v)} y={H - 4} textAnchor="middle" className="pr-axis">
            {formatCurrency(v)}
          </text>
        </g>
      ))}
      {rows.map((r, i) => {
        const y = 14 + i * ROW
        const med = r.median_price ?? 0
        return (
          <g key={r.state_code ?? r.state}>
            <text x={LABEL - 10} y={y + 4} textAnchor="end" className="pr-label">
              {r.state}
            </text>
            {r.min_price !== null && r.max_price !== null && (
              <line x1={x(r.min_price)} x2={x(r.max_price)} y1={y} y2={y} stroke="#b7c9bf" strokeWidth={2} strokeLinecap="round" />
            )}
            <circle cx={x(med)} cy={y} r={4.5} fill="#0f7a55" stroke="#fff" strokeWidth={1.5} />
            <text x={W - 4} y={y + 4} textAnchor="end" className="pr-value">
              {formatCurrency(med)}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

function niceStep(raw: number): number {
  const p = 10 ** Math.floor(Math.log10(Math.max(raw, 1)))
  const f = raw / p
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p
}
