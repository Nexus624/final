import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Activity, ArrowRight, BarChart3, Bell, CalendarClock, LineChart, MapPin, Siren, Store, Truck, Wheat } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { StateRangeChart, TrendChart } from '@/components/charts/Charts'
import { FarmerAvatar } from '@/components/common/Illustrations'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { NoDataYet } from '@/components/common/NoDataYet'
import { EmptyState } from '@/components/common/StateViews'
import { CropSelect, DataKindBadge, FreshnessBadge } from '@/components/market/HubBits'
import { LoadHistoryButton } from '@/components/market/LoadHistory'
import { SignalCard } from '@/components/market/SignalCard'
import { Button } from '@/components/ui/button'
import { findNavItem, type NavKey } from '@/config/navigation'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api } from '@/lib/api'
import { formatCurrency, formatDate, formatNumber } from '@/lib/format'
import type { Language } from '@/i18n'
import type { Overview } from '@/types/market'

function MoreLink({ to, query, children }: { to: NavKey; query?: string; children: ReactNode }) {
  return (
    <Button asChild variant="outline" size="sm">
      <Link to={`${findNavItem(to).path}${query ? `?${query}` : ''}`}>
        {children} <ArrowRight />
      </Link>
    </Button>
  )
}

function Kpi({ icon: Icon, label, value, hint }: { icon: typeof Activity; label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="glass flex min-w-0 items-center gap-3 rounded-2xl p-3">
      <span className="bg-secondary text-primary hidden size-10 shrink-0 items-center justify-center rounded-xl sm:flex">
        <Icon className="size-5" aria-hidden />
      </span>
      <div className="min-w-0">
        <div className="text-muted-foreground text-xs font-medium">{label}</div>
        <div className="text-lg font-bold tabular-nums">{value}</div>
        {hint && <div className="text-muted-foreground text-xs">{hint}</div>}
      </div>
    </div>
  )
}

function ForecastSummary({ cropId, marketKey, marketName, version }: { cropId: string; marketKey: string; marketName: string; version: number }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const q = useApiQuery(() => api.marketForecast(cropId, marketKey, 7), [cropId, marketKey, version])
  if (q.error) return <p className="text-muted-foreground text-sm">{t('dashboard.forecast.unavailable', { market: marketName })}</p>
  return (
    <QueryView q={q} slow>
      {(f) => {
        const end = f.forecast[f.forecast.length - 1]
        if (!end) return <p className="text-muted-foreground text-sm">{t('dashboard.forecast.unavailable', { market: marketName })}</p>
        const change = ((end.price - f.last_price) / f.last_price) * 100
        const direction = change > 2 ? 'up' : change < -2 ? 'down' : 'flat'
        return (
          <div className="flex flex-col gap-2">
            <p className="text-base">
              {t(`dashboard.forecast.${direction}`, {
                market: marketName,
                date: formatDate(end.date, lang),
                price: formatCurrency(end.price),
                low: formatCurrency(end.lower),
                high: formatCurrency(end.upper),
              })}
            </p>
            <p className="text-muted-foreground text-xs">
              {t('dashboard.forecast.basis', { last: formatCurrency(f.last_price), date: formatDate(f.last_observed_date, lang), days: f.data_quality.days_used })}
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <DataKindBadge kinds={f.data_kinds} />
            </div>
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">{t('common.forecastDisclaimer')}</p>
          </div>
        )
      }}
    </QueryView>
  )
}

function Dashboard({ o, cropId, setCrop }: { o: Overview; cropId: string | null; setCrop: (c: string | null) => void }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const { cropName, location, dataVersion } = useMarket()
  const crop = cropId ?? o.crop_id ?? null
  const area = { state_code: location.state_code, district: location.district }
  const signals = useApiQuery(crop ? () => api.marketSignals({ crop_id: crop, ...area }) : null, [crop, area.state_code, area.district, dataVersion])
  const best = o.best_prices ?? []
  const focus = location.market_key && best.every((b) => b.market_key !== location.market_key) ? null : best[0]
  const forecastKey = location.market_key ?? focus?.market_key ?? null
  const forecastName = location.market_name ?? focus?.market ?? ''
  const topStates = (o.regional_activity ?? []).slice(0, 8)
  const maxRecords = Math.max(1, ...topStates.map((s) => s.records))

  const demoOnly = (o.data_kinds ?? []).length > 0 && (o.data_kinds ?? []).every((k) => k === 'synthetic')

  return (
    <>
      {demoOnly && (
        <div role="alert" className="flex flex-col gap-2 rounded-2xl border-2 border-violet-300 bg-violet-50 p-4 text-violet-950 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="font-bold">{t('dashboard.demoBanner.title')}</p>
            <p className="text-sm">{t('dashboard.demoBanner.text')}</p>
          </div>
          <Button asChild className="shrink-0">
            <Link to="/data-sources">{t('dashboard.demoBanner.cta')}</Link>
          </Button>
        </div>
      )}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi icon={CalendarClock} label={t('dashboard.kpi.latest')} value={o.latest_date ? formatDate(o.latest_date, lang) : '—'} hint={<FreshnessBadge f={o.freshness} />} />
        <Kpi icon={Store} label={t('dashboard.kpi.markets')} value={formatNumber(o.markets_reporting ?? 0)} hint={t('dashboard.kpi.onLatest')} />
        <Kpi icon={Wheat} label={t('dashboard.kpi.commodities')} value={formatNumber(o.commodities_reporting ?? 0)} hint={t('dashboard.kpi.onLatest')} />
        <Kpi icon={MapPin} label={t('dashboard.kpi.states')} value={`${o.states_reporting ?? 0} / ${o.states_total ?? 36}`} hint={t('dashboard.kpi.statesHint')} />
      </div>

      <div className="glass flex flex-col gap-3 rounded-2xl p-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label htmlFor="dash-crop" className="mb-1 block text-sm font-semibold">
            {t('dashboard.crop')}
          </label>
          <CropSelect id="dash-crop" value={crop} onChange={setCrop} />
        </div>
        <div className="flex flex-wrap gap-2">
          <DataKindBadge kinds={o.data_kinds} />
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section
          icon={<LineChart className="size-5" />}
          title={t('dashboard.priceTrend.title', { crop: cropName(crop) })}
          subtitle={t('dashboard.priceTrend.subtitle')}
          actions={crop ? <MoreLink to="mandiPrices" query={`crop=${crop}`}>{t('common.viewAll')}</MoreLink> : null}
        >
          {crop && (o.price_trend?.length ?? 0) === 1 ? (
            <OneDayTrend cropId={crop} />
          ) : o.price_trend?.length ? (
            <TrendChart kind="line" data={o.price_trend.map((p) => ({ date: p.date, value: p.median_price }))} name={t('dashboard.priceTrend.series')} label={t('dashboard.priceTrend.title', { crop: cropName(crop) })} />
          ) : (
            <p className="text-muted-foreground text-sm">{t('dashboard.noTrend')}</p>
          )}
        </Section>
        <Section icon={<Truck className="size-5" />} title={t('dashboard.arrivalTrend.title', { crop: cropName(crop) })} subtitle={t('dashboard.arrivalTrend.subtitle')}>
          {o.arrival_trend?.length ? (
            <TrendChart kind="bar" format="qtl" data={o.arrival_trend.map((p) => ({ date: p.date, value: p.arrival_qtl }))} name={t('dashboard.arrivalTrend.series')} label={t('dashboard.arrivalTrend.title', { crop: cropName(crop) })} />
          ) : (
            <p className="text-muted-foreground text-sm">{t('dashboard.noArrivals')}</p>
          )}
        </Section>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Section
          className="lg:col-span-2"
          icon={<Siren className="size-5" />}
          title={t('dashboard.alerts.title')}
          subtitle={t('dashboard.alerts.subtitle')}
          actions={<MoreLink to="marketSignals" query={crop ? `crop=${crop}` : undefined}>{t('common.viewAll')}</MoreLink>}
        >
          {crop ? (
            <QueryView q={signals} slow>
              {(s) =>
                s.alerts.length ? (
                  <div className="flex flex-col gap-2">
                    {s.alerts.slice(0, 4).map((a) => (
                      <SignalCard key={a.id} alert={a} compact />
                    ))}
                  </div>
                ) : (
                  <p className="text-muted-foreground text-sm">{t('dashboard.alerts.none')}</p>
                )
              }
            </QueryView>
          ) : (
            <p className="text-muted-foreground text-sm">{t('dashboard.chooseCrop')}</p>
          )}
        </Section>
        <Section icon={<Bell className="size-5" />} title={t('dashboard.forecast.title')} subtitle={t('dashboard.forecast.subtitle')}>
          {crop && forecastKey ? (
            <ForecastSummary cropId={crop} marketKey={forecastKey} marketName={forecastName} version={dataVersion} />
          ) : (
            <p className="text-muted-foreground text-sm">{t('dashboard.forecast.needMarket')}</p>
          )}
        </Section>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Section
          icon={<Store className="size-5" />}
          title={t('dashboard.best.title')}
          subtitle={t('dashboard.best.subtitle')}
          actions={crop ? <MoreLink to="mandiPrices" query={`crop=${crop}&compare=1`}>{t('dashboard.best.compare')}</MoreLink> : null}
        >
          {best.length ? (
            <ul className="flex flex-col gap-2">
              {best.map((p) => (
                <li key={`${p.market_key}-${p.variety}`} className="flex items-center justify-between gap-2 rounded-xl bg-white/70 px-3 py-2 text-slate-900">
                  <div className="min-w-0">
                    <div className="truncate font-semibold">{p.market}</div>
                    <div className="text-muted-foreground truncate text-xs">
                      {p.district}, {p.state} · {p.variety} · {formatDate(p.date, lang)}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="font-bold tabular-nums">{formatCurrency(p.modal_price)}</div>
                    <div className="text-muted-foreground text-xs">{t('units.perQuintal')}</div>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground text-sm">{t('dashboard.best.none')}</p>
          )}
          <p className="text-muted-foreground mt-3 text-xs">{t('dashboard.best.note')}</p>
        </Section>
        <Section
          icon={<BarChart3 className="size-5" />}
          title={t('dashboard.regional.title')}
          subtitle={t('dashboard.regional.subtitle')}
          actions={<MoreLink to="marketMap">{t('dashboard.regional.map')}</MoreLink>}
        >
          {topStates.length ? (
            <ul className="flex flex-col gap-2">
              {topStates.map((s) => (
                <li key={s.state_code ?? s.state} className="grid grid-cols-[minmax(0,9rem)_1fr_auto] items-center gap-3 text-sm">
                  <span className="truncate font-medium">{s.state}</span>
                  <span className="h-2.5 rounded-full bg-slate-100">
                    <span className="block h-full rounded-full bg-[#0f9d6b]" style={{ width: `${(s.records / maxRecords) * 100}%` }} />
                  </span>
                  <span className="text-muted-foreground text-xs tabular-nums">
                    {t('dashboard.regional.row', { markets: formatNumber(s.markets), crops: formatNumber(s.commodities) })}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground text-sm">{t('dashboard.regional.none')}</p>
          )}
        </Section>
      </div>
    </>
  )
}

export function HomePage() {
  const { t } = useTranslation()
  const { location, regionName, dataVersion } = useMarket()
  const [crop, setCrop] = useState<string | null>(null)
  const overview = useApiQuery(
    () => api.overview({ crop_id: crop, state_code: location.state_code, district: location.district }),
    [crop, location.state_code, location.district, dataVersion],
  )
  const place = location.market_name ?? location.district ?? (location.state_code ? regionName(location.state_code) : t('location.allIndia'))

  return (
    <div className="flex flex-col gap-6">
      <section className="glass flex items-center gap-4 rounded-3xl p-4 text-slate-900 sm:p-5">
        <FarmerAvatar decorative className="size-14 shrink-0 sm:size-16" />
        <div className="min-w-0">
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">{t('dashboard.title')}</h1>
          <p className="text-slate-600">{t('dashboard.subtitle', { place })}</p>
        </div>
      </section>
      <QueryView q={overview}>
        {(o) =>
          !o.has_data ? (
            <NoDataYet />
          ) : !o.area_has_data ? (
            <EmptyState title={t('dashboard.areaEmpty.title', { place })} description={t('dashboard.areaEmpty.description')} />
          ) : (
            <Dashboard o={o} cropId={crop} setCrop={setCrop} />
          )
        }
      </QueryView>
    </div>
  )
}

/**
 * Only one day is stored, so a trend line would be a single dot. Show what that day does tell us
 * (prices across states, from the same records) and offer to load the official history.
 */
function OneDayTrend({ cropId }: { cropId: string }) {
  const { t } = useTranslation()
  const { cropName, location, regions, dataVersion } = useMarket()
  const q = useApiQuery(() => api.marketPrices({ crop_id: cropId, limit: 500 }), [cropId, dataVersion])
  const rows = q.data?.rows ?? []
  const mine = location.market_key ? rows.find((r) => r.market_key === location.market_key) : undefined
  const stateCode = mine?.state_code ?? location.state_code ?? rows[0]?.state_code ?? null
  const stateName = mine?.state ?? regions.find((r) => r.code === stateCode)?.name ?? rows[0]?.state ?? ''
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-2 rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-900">
        <p>{t('prediction.needsHistory.oneDay')}</p>
        <LoadHistoryButton cropId={cropId} stateCode={stateCode} stateName={stateName} marketKey={mine?.market_key} marketName={mine?.market} />
      </div>
      {(q.data?.by_state?.length ?? 0) > 1 && (
        <div>
          <p className="mb-1 text-sm font-semibold">{t('mandi.byState.title', { crop: cropName(cropId) })}</p>
          <StateRangeChart rows={q.data!.by_state!} label={t('mandi.byState.title', { crop: cropName(cropId) })} />
        </div>
      )}
    </div>
  )
}
