import { useTranslation } from 'react-i18next'
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  ErrorBar,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { Language } from '@/i18n'
import { dateLocale, formatCurrency, formatNumber } from '@/lib/format'
import type { ForecastPoint } from '@/types/analytics'

/** Shared, recessive chart styling. */
const AXIS = { stroke: '#cbd5e1', fontSize: 12, tickLine: false, tick: { fill: '#475569' } } as const
const GRID = { stroke: '#e2e8f0', strokeDasharray: '0', vertical: false } as const
const TOOLTIP_STYLE = {
  contentStyle: { borderRadius: 12, border: '1px solid #e2e8f0', boxShadow: '0 8px 24px -12px rgb(0 0 0 / 0.35)', fontSize: 13 },
  labelStyle: { fontWeight: 600, color: '#0f172a' },
} as const

const shortDate = (iso: string, lang: Language) =>
  new Intl.DateTimeFormat(dateLocale(lang), { day: 'numeric', month: 'short' }).format(new Date(iso))
const rupees = (v: number) => `₹${formatNumber(v, 0)}`

/** Recorded history (solid), prediction (dashed) and its likely range (band). Same price axis. */
export function PriceForecastChart({
  history,
  forecast,
  color = '#0f9d6b',
  height = 320,
}: {
  history: { date: string; price: number }[]
  forecast: ForecastPoint[]
  color?: string
  height?: number
}) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const last = history[history.length - 1]
  const data = [
    ...history.map((h) => ({ date: h.date, history: h.price })),
    ...forecast.map((f) => ({ date: f.date, forecast: f.price, band: [f.lower, f.upper] as [number, number] })),
  ]
  // Join the dashed prediction line to the last recorded point.
  if (last) Object.assign(data[history.length - 1], { forecast: last.price, band: [last.price, last.price] })
  return (
    <div role="img" aria-label={t('prediction.chartTitle')} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 10, right: 12, bottom: 0, left: 4 }}>
          <CartesianGrid {...GRID} />
          <XAxis dataKey="date" {...AXIS} tickFormatter={(d) => shortDate(d, lang)} minTickGap={28} />
          <YAxis {...AXIS} width={64} tickFormatter={rupees} domain={['auto', 'auto']} />
          <Tooltip
            {...TOOLTIP_STYLE}
            labelFormatter={(d) => shortDate(String(d), lang)}
            formatter={(v, name) =>
              Array.isArray(v) ? [`${rupees(Number(v[0]))} – ${rupees(Number(v[1]))}`, name] : [formatCurrency(Number(v)), name]
            }
          />
          <Legend wrapperStyle={{ fontSize: 13 }} />
          <Area dataKey="band" name={t('prediction.chart.range')} stroke="none" fill={color} fillOpacity={0.16} isAnimationActive={false} />
          <Line dataKey="history" name={t('prediction.chart.history')} stroke="#334155" strokeWidth={2} dot={false} isAnimationActive={false} />
          <Line
            dataKey="forecast"
            name={t('prediction.chart.forecast')}
            stroke={color}
            strokeWidth={2.5}
            strokeDasharray="6 4"
            dot={{ r: 3, fill: color }}
            isAnimationActive={false}
          />
          {last && <ReferenceLine x={last.date} stroke="#94a3b8" strokeDasharray="3 3" label={{ value: t('prediction.chart.lastRecord'), fontSize: 11, fill: '#64748b', position: 'insideTopLeft' }} />}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}

/** Fixed-order categorical palette for up to 6 markets (validated for colour-blind separation). Colour follows the market, not its rank. */
export const SERIES_COLORS = ['#0f9d6b', '#2563eb', '#d97706', '#9333ea', '#db2777', '#0891b2'] as const

/** One measure over time: a line for prices, bars for quantities. */
export function TrendChart({
  data,
  kind,
  label,
  name,
  format = 'rupees',
  height = 220,
  categoryAxis,
  marks,
}: {
  data: { date: string; value: number | null }[]
  kind: 'line' | 'bar'
  label: string
  name: string
  format?: 'rupees' | 'qtl'
  height?: number
  /** x values are labels (e.g. "+30%"), not dates */
  categoryAxis?: boolean
  /** vertical markers at given x values (line charts only), e.g. "now" and "your scenario" */
  marks?: { x: string; label: string; color: string }[]
}) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const fmt = format === 'rupees' ? rupees : (v: number) => formatNumber(v, 0)
  const xf = (d: unknown) => (categoryAxis ? String(d) : shortDate(String(d), lang))
  const tip = (v: unknown) => (format === 'rupees' ? formatCurrency(Number(v)) : `${formatNumber(Number(v), 0)} ${t('units.qtl')}`)
  return (
    <div role="img" aria-label={label} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        {kind === 'line' ? (
          <LineChart data={data} margin={{ top: 10, right: 12, bottom: 0, left: 4 }}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="date" {...AXIS} tickFormatter={xf} minTickGap={28} />
            <YAxis {...AXIS} width={64} tickFormatter={fmt} domain={['auto', 'auto']} />
            <Tooltip {...TOOLTIP_STYLE} labelFormatter={xf} formatter={(v) => [tip(v), name]} />
            {marks?.map((m) => (
              <ReferenceLine
                key={m.x + m.label}
                x={m.x}
                stroke={m.color}
                strokeDasharray="4 3"
                label={{ value: m.label, position: 'insideTop', fill: m.color, fontSize: 11, fontWeight: 600 }}
              />
            ))}
            <Line dataKey="value" name={name} stroke={SERIES_COLORS[0]} strokeWidth={2} dot={false} connectNulls isAnimationActive={false} />
          </LineChart>
        ) : (
          <BarChart data={data} margin={{ top: 10, right: 12, bottom: 0, left: 4 }}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="date" {...AXIS} tickFormatter={xf} minTickGap={28} />
            <YAxis {...AXIS} width={64} tickFormatter={fmt} />
            <Tooltip {...TOOLTIP_STYLE} cursor={{ fill: 'rgb(15 23 42 / 0.05)' }} labelFormatter={xf} formatter={(v) => [tip(v), name]} />
            <Bar dataKey="value" name={name} fill={SERIES_COLORS[1]} radius={[4, 4, 0, 0]} maxBarSize={18} isAnimationActive={false} />
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  )
}

/** Several markets over time (price or arrivals), one line per market, colours in fixed order. */
export function MultiSeriesChart({
  points,
  series,
  format = 'rupees',
  label,
  height = 300,
}: {
  points: Record<string, number | string | null>[]
  series: { key: string; name: string }[]
  format?: 'rupees' | 'qtl'
  label: string
  height?: number
}) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const fmt = format === 'rupees' ? rupees : (v: number) => formatNumber(v, 0)
  return (
    <div role="img" aria-label={label} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={points} margin={{ top: 10, right: 12, bottom: 0, left: 4 }}>
          <CartesianGrid {...GRID} />
          <XAxis dataKey="date" {...AXIS} tickFormatter={(d) => shortDate(String(d), lang)} minTickGap={28} />
          <YAxis {...AXIS} width={64} tickFormatter={fmt} domain={['auto', 'auto']} />
          <Tooltip
            {...TOOLTIP_STYLE}
            labelFormatter={(d) => shortDate(String(d), lang)}
            formatter={(v, name) => [format === 'rupees' ? formatCurrency(Number(v)) : `${formatNumber(Number(v), 0)} ${t('units.qtl')}`, name]}
          />
          {series.length > 1 && <Legend wrapperStyle={{ fontSize: 13 }} />}
          {series.map((s, i) => (
            <Line
              key={s.key}
              dataKey={s.key}
              name={s.name}
              stroke={SERIES_COLORS[i % SERIES_COLORS.length]}
              strokeWidth={2}
              // With only a few reported days a line alone is nearly invisible: mark each day.
              dot={points.length <= 20 ? { r: 4, strokeWidth: 2, fill: '#fff' } : false}
              connectNulls
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

export interface StateRange {
  state: string
  mandis: number
  median_price: number | null
  min_price: number | null
  max_price: number | null
}

/** One crop's latest modal price per state: bar = median mandi, whisker = lowest to highest mandi. */
export function StateRangeChart({ rows, label }: { rows: StateRange[]; label: string }) {
  const { t } = useTranslation()
  const data = rows
    .filter((r) => r.median_price !== null)
    .map((r) => ({
      ...r,
      range: [(r.median_price ?? 0) - (r.min_price ?? r.median_price ?? 0), (r.max_price ?? r.median_price ?? 0) - (r.median_price ?? 0)],
    }))
  const height = Math.max(160, data.length * 34 + 40)
  return (
    <div role="img" aria-label={label} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 24, bottom: 4, left: 4 }} barCategoryGap={8}>
          <CartesianGrid stroke="#e2e8f0" horizontal={false} />
          <XAxis type="number" {...AXIS} tickFormatter={rupees} />
          <YAxis type="category" dataKey="state" {...AXIS} width={132} interval={0} />
          <Tooltip
            {...TOOLTIP_STYLE}
            cursor={{ fill: 'rgb(15 157 107 / 0.08)' }}
            content={({ active, payload }) => {
              const r = active && payload?.[0]?.payload as StateRange | undefined
              if (!r) return null
              return (
                <div className="rounded-xl border bg-white px-3 py-2 text-sm text-slate-900 shadow-lg">
                  <div className="font-semibold">{r.state}</div>
                  <div>
                    {t('mandi.byState.median')}: <strong>{formatCurrency(r.median_price ?? 0)}</strong>
                  </div>
                  <div className="text-slate-600">
                    {t('mandi.byState.range')}: {formatCurrency(r.min_price ?? 0)} – {formatCurrency(r.max_price ?? 0)}
                  </div>
                  <div className="text-slate-600">{t('mandi.byState.mandis', { count: r.mandis })}</div>
                </div>
              )
            }}
          />
          <Bar dataKey="median_price" fill="#0f9d6b" radius={[0, 4, 4, 0]} isAnimationActive={false}>
            <ErrorBar dataKey="range" direction="x" width={6} stroke="#0f172a" strokeWidth={1.5} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
