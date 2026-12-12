import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { Calculator, History, LineChart, LocateFixed, MapPin } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { MultiSeriesChart, PriceForecastChart } from '@/components/charts/Charts'
import { ApiErrorView } from '@/components/common/ApiErrorView'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { DataKindBadge } from '@/components/market/HubBits'
import { LoadHistoryButton, NeedsHistory } from '@/components/market/LoadHistory'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect } from '@/components/ui/native-select'
import { Segmented } from '@/components/ui/segmented'
import { num, Table, Td, Th } from '@/components/ui/table'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api, describeError, type ApiErrorInfo } from '@/lib/api'
import { formatCurrency, formatDate } from '@/lib/format'
import type { Language } from '@/i18n'
import type { CompareResult, DistanceRequest, DistanceRow, MarketForecast, PriceRow } from '@/types/market'

/** Panels shared by Mandi Prices, Best Market and Price Prediction (all crops, all mandis). */

export function HistoryPanel({
  cropId,
  keys,
  names,
  loadFor,
}: {
  cropId: string
  keys: string[]
  names: Record<string, string>
  /** State to offer a "load past prices" button for when there is only one day of history. */
  loadFor?: { stateCode: string | null; stateName: string; marketKey?: string; marketName?: string | null }
}) {
  const { t } = useTranslation()
  const { dataVersion } = useMarket()
  const [measure, setMeasure] = useState<'price' | 'arrivals'>('price')
  const [days, setDays] = useState(90)
  const q = useApiQuery(() => api.marketHistory(cropId, keys, days), [cropId, keys.join('|'), days, dataVersion])
  return (
    <Section
      icon={<History className="size-5" />}
      title={t('mandi.history.title')}
      subtitle={t('mandi.history.subtitle')}
      actions={
        <>
          <Segmented
            size="sm"
            label={t('mandi.history.measure')}
            value={measure}
            onChange={(v) => setMeasure(v as 'price' | 'arrivals')}
            options={[
              { value: 'price', label: t('mandi.history.price') },
              { value: 'arrivals', label: t('mandi.history.arrivals') },
            ]}
          />
          <NativeSelect aria-label={t('mandi.history.period')} value={days} onChange={(e) => setDays(Number(e.target.value))} className="h-10 w-32">
            {[30, 90, 180, 365].map((d) => (
              <option key={d} value={d}>
                {t('mandi.history.days', { count: d })}
              </option>
            ))}
          </NativeSelect>
        </>
      }
    >
      <QueryView q={q}>
        {(d) => {
          const byDate = new Map<string, Record<string, number | string | null>>()
          for (const s of d.series)
            for (const p of s.points) {
              const row = byDate.get(p.date) ?? { date: p.date }
              row[s.market_key] = measure === 'price' ? p.modal_price : p.arrival_qtl
              byDate.set(p.date, row)
            }
          const points = [...byDate.values()].sort((a, b) => String(a.date).localeCompare(String(b.date)))
          const shown = d.series.filter((s) => s.available && s.points.some((p) => (measure === 'price' ? p.modal_price : p.arrival_qtl) !== null))
          if (!shown.length)
            return <p className="text-muted-foreground text-sm">{measure === 'arrivals' ? t('mandi.history.noArrivals') : t('mandi.history.none')}</p>
          return (
            <>
              <MultiSeriesChart
                points={points}
                series={shown.map((s) => ({ key: s.market_key, name: names[s.market_key] ?? s.market ?? s.market_key }))}
                format={measure === 'price' ? 'rupees' : 'qtl'}
                label={t('mandi.history.title')}
              />
              {points.length <= 1 && (
                <div className="mt-2 flex flex-col gap-2 rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-900">
                  <p>{t('prediction.needsHistory.oneDay')}</p>
                  {loadFor && <LoadHistoryButton
                      cropId={cropId}
                      stateCode={loadFor.stateCode}
                      stateName={loadFor.stateName}
                      marketKey={loadFor.marketKey}
                      marketName={loadFor.marketName}
                    />}
                </div>
              )}
              <div className="mt-2 flex flex-wrap gap-2 text-xs">
                {shown.map((s) => (
                  <span key={s.market_key} className="text-muted-foreground">
                    {names[s.market_key] ?? s.market}: {s.variety} <DataKindBadge kinds={s.data_kinds} />
                  </span>
                ))}
              </div>
            </>
          )
        }}
      </QueryView>
    </Section>
  )
}

export function ForecastPanel({ cropId, rows, showAccuracy, horizon = 7 }: { cropId: string; rows: PriceRow[]; showAccuracy?: boolean; horizon?: number }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const { dataVersion } = useMarket()
  const options = useMemo(() => [...new Map(rows.map((r) => [r.market_key, r])).values()], [rows])
  const [key, setKey] = useState(options[0]?.market_key ?? '')
  const active = options.some((o) => o.market_key === key) ? key : (options[0]?.market_key ?? '')
  const q = useApiQuery(active ? () => api.marketForecast(cropId, active, horizon) : null, [cropId, active, horizon, dataVersion])
  if (!options.length) return null
  return (
    <Section
      icon={<LineChart className="size-5" />}
      title={t('mandi.forecast.title')}
      subtitle={t('mandi.forecast.subtitle')}
      actions={
        <NativeSelect aria-label={t('location.mandi')} value={active} onChange={(e) => setKey(e.target.value)} className="h-10 min-w-48">
          {options.map((o) => (
            <option key={o.market_key} value={o.market_key}>
              {o.market}, {o.state}
            </option>
          ))}
        </NativeSelect>
      }
    >
      {q.error && (q.error.code === 'insufficient_history' || q.error.code === 'no_series') ? (
        <NeedsHistory error={q.error} cropId={cropId} row={options.find((o) => o.market_key === active) ?? options[0]} />
      ) : q.error ? (
        <ApiErrorView error={q.error} onRetry={q.refetch} />
      ) : (
        <QueryView q={q} slow>
          {(f) => (
            <div className="flex flex-col gap-3">
              <PriceForecastChart history={f.history.slice(-60).map((h) => ({ date: h.date, price: h.price }))} forecast={f.forecast} height={260} />
              <p className="text-muted-foreground text-xs">
                {t('mandi.forecast.basis', {
                  variety: f.variety,
                  days: f.data_quality.days_used,
                  filled: f.data_quality.filled_days,
                  date: formatDate(f.last_observed_date, lang),
                })}
              </p>
              <DataKindBadge kinds={f.data_kinds} className="self-start" />
              {showAccuracy && <ForecastAccuracy f={f} />}
              <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">{t('common.forecastDisclaimer')}</p>
            </div>
          )}
        </QueryView>
      )}
    </Section>
  )
}

export function NetRevenuePanel({ cropId, rows, defaultQuantity }: { cropId: string; rows: PriceRow[]; defaultQuantity?: number }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const markets = useMemo(() => [...new Map(rows.map((r) => [r.market_key, r])).values()], [rows])
  const [qty, setQty] = useState(String(defaultQuantity ?? 10))
  const [rate, setRate] = useState('0.45')
  const [other, setOther] = useState('0')
  const [maxAge, setMaxAge] = useState('7')
  const [distances, setDistances] = useState<Record<string, string>>({})
  const [result, setResult] = useState<CompareResult | null>(null)
  const [error, setError] = useState<ApiErrorInfo | null>(null)
  const [busy, setBusy] = useState(false)

  // Automatic distances: from the device location (if the farmer allows it) or the location chosen
  // in the top bar. Estimated, labelled, and always overridable by typing a distance.
  const { location } = useMarket()
  const [gps, setGps] = useState<{ lat: number; lon: number } | null>(null)
  const [gpsState, setGpsState] = useState<'idle' | 'asking' | 'denied' | 'unavailable'>('idle')
  const origin: Omit<DistanceRequest, 'market_keys'> | null = gps
    ? { origin_lat: gps.lat, origin_lon: gps.lon }
    : location.market_key
      ? { origin_market_key: location.market_key, origin_state_code: location.state_code, origin_district: location.district }
      : location.state_code && location.district
        ? { origin_state_code: location.state_code, origin_district: location.district }
        : null
  const marketKeys = markets.map((m) => m.market_key)
  const dq = useApiQuery(origin ? () => api.marketDistances({ market_keys: marketKeys, ...origin }) : null, [JSON.stringify(origin), marketKeys.join('|')])
  const auto = useMemo(() => new Map((dq.data?.markets ?? []).map((d) => [d.market_key, d])), [dq.data])
  const typed = (key: string) => distances[key] !== undefined && distances[key] !== ''
  const effective = (key: string): number | null => {
    if (typed(key)) return Number(distances[key])
    const a = auto.get(key)
    return a?.available && a.road_km_estimate !== undefined ? a.road_km_estimate : null
  }
  function locateMe() {
    if (!('geolocation' in navigator)) return setGpsState('unavailable')
    setGpsState('asking')
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setGps({ lat: Number(p.coords.latitude.toFixed(4)), lon: Number(p.coords.longitude.toFixed(4)) })
        setGpsState('idle')
      },
      (e) => setGpsState(e.code === e.PERMISSION_DENIED ? 'denied' : 'unavailable'),
      { enableHighAccuracy: false, timeout: 15_000, maximumAge: 600_000 },
    )
  }

  const quantity = Number(qty)
  const valid = quantity > 0 && Number(rate) >= 0 && Number(other) >= 0 && Number(maxAge) >= 0

  async function run() {
    setBusy(true)
    setError(null)
    try {
      const res = await api.marketCompare({
        crop_id: cropId,
        quantity_qtl: quantity,
        transport_rate_per_qtl_per_km: Number(rate),
        other_expenses_per_qtl: Number(other),
        max_price_age_days: Number(maxAge),
        markets: markets.map((m) => ({
          market_key: m.market_key,
          distance_km: effective(m.market_key),
        })),
      })
      setResult(res)
    } catch (e) {
      setError(describeError(e))
      setResult(null)
    } finally {
      setBusy(false)
    }
  }

  // Recalculate by itself shortly after any input changes, so prices appear without a click.
  const runRef = useRef(run)
  useLayoutEffect(() => {
    runRef.current = run
  })
  const inputsKey = JSON.stringify([cropId, qty, rate, other, maxAge, markets.map((m) => [m.market_key, effective(m.market_key)])])
  useEffect(() => {
    if (!valid || !markets.length) return
    const id = window.setTimeout(() => void runRef.current(), 450)
    return () => window.clearTimeout(id)
  }, [inputsKey, valid, markets.length])

  const name = (key: string) => result?.rows.find((r) => r.market_key === key)?.market ?? key
  return (
    <Section icon={<Calculator className="size-5" />} title={t('mandi.net.title')} subtitle={t('mandi.net.subtitle')}>
      <div className="grid gap-3 sm:grid-cols-4">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="net-qty">{t('mandi.net.quantity')}</Label>
          <Input id="net-qty" type="number" inputMode="decimal" min={0} value={qty} onChange={(e) => setQty(e.target.value)} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="net-rate">{t('mandi.net.rate')}</Label>
          <Input id="net-rate" type="number" inputMode="decimal" min={0} step="0.05" value={rate} onChange={(e) => setRate(e.target.value)} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="net-other">{t('mandi.net.other')}</Label>
          <Input id="net-other" type="number" inputMode="decimal" min={0} value={other} onChange={(e) => setOther(e.target.value)} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="net-age">{t('mandi.net.maxAge')}</Label>
          <Input id="net-age" type="number" inputMode="numeric" min={0} value={maxAge} onChange={(e) => setMaxAge(e.target.value)} />
        </div>
      </div>
      <div className="mt-4 flex flex-col gap-2 rounded-xl bg-white/70 p-3 text-sm text-slate-900 sm:flex-row sm:items-center sm:justify-between">
        <p className="flex items-start gap-2">
          <MapPin className="mt-0.5 size-4 shrink-0 text-emerald-700" />
          <span>
            {gps
              ? t('mandi.net.auto.fromDevice')
              : origin
                ? t('mandi.net.auto.fromPlace', { place: location.market_name || location.district || '' })
                : t('mandi.net.auto.noOrigin')}
            {dq.loading && origin && <span className="text-muted-foreground"> · {t('mandi.net.auto.finding')}</span>}
          </span>
        </p>
        <Button variant="outline" size="sm" onClick={locateMe} disabled={gpsState === 'asking'}>
          <LocateFixed /> {gpsState === 'asking' ? t('mandi.net.auto.asking') : t('mandi.net.auto.useDevice')}
        </Button>
      </div>
      {(gpsState === 'denied' || gpsState === 'unavailable') && (
        <p className="mt-2 text-xs text-amber-800">{t(`mandi.net.auto.${gpsState}` as 'mandi.net.auto.denied')}</p>
      )}
      {dq.error && <ApiErrorView error={dq.error} onRetry={dq.refetch} />}
      <div className="mt-3 overflow-x-auto">
        <Table>
          <thead>
            <tr>
              <Th>{t('location.mandi')}</Th>
              <Th className={num}>{t('mandi.net.distance')}</Th>
              <Th className={num}>{t('mandi.net.price')}</Th>
              <Th className={num}>{t('mandi.net.transport')}</Th>
              <Th className={num}>{t('mandi.net.net')}</Th>
            </tr>
          </thead>
          <tbody>
            {markets.map((m) => {
              const r = result?.rows.find((x) => x.market_key === m.market_key)
              return (
                <tr key={m.market_key} className={r?.rank === 1 ? 'bg-emerald-50' : undefined}>
                  <Td>
                    <div className="font-medium">
                      {r?.rank ? `${r.rank}. ` : ''}
                      {m.market}
                    </div>
                    <div className="text-muted-foreground text-xs">
                      {m.district}, {m.state}
                    </div>
                  </Td>
                  <Td className={num}>
                    <Input
                      aria-label={t('mandi.net.distanceFor', { market: m.market })}
                      type="number"
                      inputMode="decimal"
                      min={0}
                      className="h-9 w-24 text-right"
                      value={distances[m.market_key] ?? ''}
                      placeholder={auto.get(m.market_key)?.road_km_estimate !== undefined ? String(auto.get(m.market_key)?.road_km_estimate) : ''}
                      onChange={(e) => setDistances((d) => ({ ...d, [m.market_key]: e.target.value }))}
                    />
                    <AutoDistanceNote row={auto.get(m.market_key)} typed={typed(m.market_key)} />
                  </Td>
                  <Td className={num}>
                    {r?.price !== undefined ? (
                      <>
                        {formatCurrency(r.price)}
                        <div className="text-muted-foreground text-xs">{r.price_date ? formatDate(r.price_date, lang) : ''}</div>
                      </>
                    ) : r && !r.available ? (
                      <span className="text-muted-foreground text-xs">{t(`mandi.net.reasons.${r.reason ?? 'no_recent_price'}` as 'mandi.net.reasons.no_recent_price')}</span>
                    ) : (
                      '—'
                    )}
                  </Td>
                  <Td className={num}>{r?.transport_total !== undefined && r?.transport_total !== null ? formatCurrency(r.transport_total) : r?.available ? t('mandi.net.noDistance') : '—'}</Td>
                  <Td className={num}>
                    {r?.net !== undefined && r?.net !== null ? (
                      <>
                        <span className="font-bold">{formatCurrency(r.net)}</span>
                        {r.stale && <div className="text-xs text-amber-700">{t('mandi.net.stale')}</div>}
                      </>
                    ) : r?.available && r.gross !== undefined ? (
                      <>
                        <span className="text-slate-700">{formatCurrency((r.gross ?? 0) - (r.other_expenses_total ?? 0))}</span>
                        <div className="text-muted-foreground text-xs">{t('mandi.net.beforeTransport')}</div>
                      </>
                    ) : (
                      '—'
                    )}
                  </Td>
                </tr>
              )
            })}
          </tbody>
        </Table>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Button size="lg" onClick={run} disabled={!valid || busy}>
          <Calculator /> {busy ? t('common.calculating') : t('mandi.net.run')}
        </Button>
        <span className="text-muted-foreground text-xs">{t('mandi.net.hint')}</span>
      </div>
      {error && <ApiErrorView error={error} onRetry={run} />}
      {result && (
        <div className="mt-3 rounded-xl bg-white/70 p-3 text-sm text-slate-900">
          {result.explanation.best ? (
            <p>
              {t('mandi.net.best', { market: name(result.explanation.best) })}
              {result.explanation.next && result.explanation.margin_over_next !== undefined
                ? ` ${t('mandi.net.margin', { amount: formatCurrency(result.explanation.margin_over_next), next: name(result.explanation.next) })}`
                : ''}
            </p>
          ) : (
            <p>{t('mandi.net.noBest')}</p>
          )}
          {result.explanation.highest_price_market &&
            result.explanation.highest_price_market !== result.explanation.best &&
            result.explanation.highest_price_net_loss !== null &&
            result.explanation.highest_price_net_loss !== undefined && (
              <p className="mt-1">
                {t('mandi.net.highestNotBest', {
                  market: name(result.explanation.highest_price_market),
                  amount: formatCurrency(result.explanation.highest_price_net_loss),
                })}
              </p>
            )}
          {result.missing_transport.length > 0 && (
            <p className="mt-1 text-amber-800">{t('mandi.net.missing', { markets: result.missing_transport.map(name).join(', ') })}</p>
          )}
          <p className="text-muted-foreground mt-2 text-xs">{t('mandi.net.formula')}</p>
          {dq.data?.origin_found && <p className="text-muted-foreground mt-1 text-xs">{t('mandi.net.auto.method', { factor: dq.data.road_factor })}</p>}
        </div>
      )}
    </Section>
  )
}

/** Under each distance box: where an automatic distance came from, or why there is none. */
function AutoDistanceNote({ row, typed }: { row: DistanceRow | undefined; typed: boolean }) {
  const { t } = useTranslation()
  if (!row) return null
  if (typed) return <div className="text-muted-foreground mt-0.5 text-[11px]">{t('mandi.net.auto.yours')}</div>
  if (row.available)
    return (
      <div className="mt-0.5 text-[11px] text-emerald-800">
        {t(row.basis === 'mandi' ? 'mandi.net.auto.estMandi' : 'mandi.net.auto.estDistrict')}
      </div>
    )
  if (row.reason === 'no_origin') return null
  return <div className="mt-0.5 text-[11px] text-amber-800">{t(`mandi.net.auto.reasons.${row.reason ?? 'no_coordinates'}` as 'mandi.net.auto.reasons.no_coordinates')}</div>
}

/** Held-out accuracy of every model tried, so the forecast's reliability is visible (no invented score). */
function ForecastAccuracy({ f }: { f: MarketForecast }) {
  const { t } = useTranslation()
  const models = f.models.filter((m) => m.available)
  if (!models.length) return null
  return (
    <div className="overflow-x-auto">
      <p className="mb-1 text-sm font-semibold">{t('prediction.accuracy.title')}</p>
      <Table>
        <thead>
          <tr>
            <Th>{t('prediction.accuracy.model')}</Th>
            <Th className={num}>{t('prediction.accuracy.mae')}</Th>
            <Th className={num}>{t('prediction.accuracy.mape')}</Th>
          </tr>
        </thead>
        <tbody>
          {models.map((m) => (
            <tr key={m.id} className={m.id === f.selected_model ? 'bg-emerald-50' : undefined}>
              <Td>
                {t(`prediction.models.${m.id}` as 'prediction.models.naive')}
                {m.id === f.selected_model && <span className="ml-2 text-xs font-semibold text-emerald-700">{t('prediction.accuracy.used')}</span>}
              </Td>
              <Td className={num}>{m.mae !== undefined ? formatCurrency(m.mae) : '—'}</Td>
              <Td className={num}>{m.mape !== undefined ? `${m.mape.toFixed(1)}%` : '—'}</Td>
            </tr>
          ))}
        </tbody>
      </Table>
      <p className="text-muted-foreground mt-1 text-xs">
        {t('prediction.accuracy.method', { windows: f.evaluation.windows, points: f.evaluation.test_points })}
      </p>
    </div>
  )
}
