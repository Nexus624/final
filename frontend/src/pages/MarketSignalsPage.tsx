import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { BookOpen, Scale, Siren } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { StatusBadge } from '@/components/common/Badges'
import { DetailsToggle } from '@/components/common/DetailsToggle'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { EmptyState } from '@/components/common/StateViews'
import { AreaPicker, BasisBadge, CropSelect, FreshnessBadge, SourceLine, type AreaValue } from '@/components/market/HubBits'
import { formatMetric, SignalCard } from '@/components/market/SignalCard'
import { Label } from '@/components/ui/label'
import { NativeSelect } from '@/components/ui/native-select'
import { num, Table, Td, Th } from '@/components/ui/table'
import { useDetails } from '@/context/DetailsContext'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api } from '@/lib/api'
import type { SignalType } from '@/types/market'

const TYPES: SignalType[] = ['excess_arrivals', 'oversupply', 'wastage_risk', 'shortage', 'price_drop', 'price_rise', 'volatility']

export function MarketSignalsPage() {
  const { t } = useTranslation()
  const { location, dataVersion, cropName } = useMarket()
  const { showDetails } = useDetails()
  const [params, setParams] = useSearchParams()
  const cropId = params.get('crop')
  const [area, setArea] = useState<AreaValue>({ state_code: location.state_code, district: location.district, market_key: null })
  const [type, setType] = useState<SignalType | ''>('')
  const [severity, setSeverity] = useState<'' | 'high' | 'medium' | 'low'>('')

  const q = useApiQuery(
    () => api.marketSignals({ crop_id: cropId, state_code: area.state_code, district: area.district, market_key: area.market_key }),
    [cropId, area.state_code, area.district, area.market_key, dataVersion],
  )
  const setCrop = (c: string | null) => {
    const next = new URLSearchParams(params)
    if (c) next.set('crop', c)
    else next.delete('crop')
    setParams(next, { replace: true })
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="marketSignals" actions={<DetailsToggle />} />
      <div className="glass grid gap-3 rounded-2xl p-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sig-crop">{t('filters.crop')}</Label>
          <CropSelect id="sig-crop" value={cropId} onChange={setCrop} allowAll />
        </div>
        <AreaPicker idPrefix="sig" value={area} onChange={setArea} />
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sig-type">{t('signals.filterType')}</Label>
          <NativeSelect id="sig-type" value={type} onChange={(e) => setType(e.target.value as SignalType | '')}>
            <option value="">{t('signals.allTypes')}</option>
            {TYPES.map((x) => (
              <option key={x} value={x}>
                {t(`signals.types.${x}`)}
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sig-sev">{t('signals.filterSeverity')}</Label>
          <NativeSelect id="sig-sev" value={severity} onChange={(e) => setSeverity(e.target.value as typeof severity)}>
            <option value="">{t('signals.allSeverities')}</option>
            {(['high', 'medium', 'low'] as const).map((s) => (
              <option key={s} value={s}>
                {t(`severity.${s}`)}
              </option>
            ))}
          </NativeSelect>
        </div>
      </div>

      <QueryView q={q} slow>
        {(d) => {
          const alerts = d.alerts.filter((a) => (!type || a.type === type) && (!severity || a.severity === severity))
          return (
            <>
              {d.has_arrivals === false && d.markets.length > 0 && (
                <p className="glass rounded-2xl p-3 text-sm text-amber-900">{t('signals.noArrivalsNote')}</p>
              )}
              <Section
                icon={<Siren className="size-5" />}
                title={t('signals.alertsTitle', { count: alerts.length })}
                subtitle={t('signals.alertsSubtitle')}
                actions={<FreshnessBadge f={d.summary.freshness} />}
              >
                {alerts.length === 0 ? (
                  <EmptyState title={d.markets.length ? t('signals.noneTitle') : t('signals.noDataTitle')} description={d.markets.length ? t('signals.noneDescription') : t('signals.noDataDescription')} />
                ) : (
                  <div className="grid gap-3 lg:grid-cols-2">
                    {alerts.slice(0, 60).map((a) => (
                      <SignalCard key={a.id} alert={a} />
                    ))}
                  </div>
                )}
                {alerts.length > 60 && <p className="text-muted-foreground mt-2 text-xs">{t('signals.more', { shown: 60, total: alerts.length })}</p>}
                <SourceLine sources={d.summary.sources} latest={d.summary.latest_date} />
              </Section>

              {d.markets.length > 0 && (
                <Section icon={<Scale className="size-5" />} title={t('signals.marketsTitle')} subtitle={t('signals.marketsSubtitle')}>
                  <div className="max-h-[32rem] overflow-auto">
                    <Table>
                      <thead className="sticky top-0 bg-white">
                        <tr>
                          <Th>{t('location.mandi')}</Th>
                          {!cropId && <Th>{t('filters.crop')}</Th>}
                          <Th>{t('signals.cols.status')}</Th>
                          <Th className={num}>{t('metrics.recent_price')}</Th>
                          <Th className={num}>{t('metrics.price_change_pct')}</Th>
                          <Th className={num}>
                            {t('metrics.supply_qtl_per_day')} <BasisBadge basis="observed" />
                          </Th>
                          <Th className={num}>
                            {t('metrics.estimated_demand_qtl_per_day')} <BasisBadge basis="estimated" />
                          </Th>
                          {showDetails && <Th className={num}>{t('metrics.arrival_ratio')}</Th>}
                          {showDetails && <Th className={num}>{t('metrics.volatility_cv_pct')}</Th>}
                          {showDetails && <Th className={num}>{t('metrics.supply_share_in_state_pct')}</Th>}
                          {showDetails && <Th>{t('signals.cols.demandBasis')}</Th>}
                        </tr>
                      </thead>
                      <tbody>
                        {d.markets.slice(0, 300).map((m) => (
                          <tr key={`${m.crop_id}-${m.market_key}`}>
                            <Td>
                              <div className="font-medium">{m.market}</div>
                              <div className="text-muted-foreground text-xs">
                                {m.district}, {m.state}
                              </div>
                            </Td>
                            {!cropId && <Td>{cropName(m.crop_id)}</Td>}
                            <Td>
                              <StatusBadge status={m.status} />
                            </Td>
                            <Td className={num}>{formatMetric('recent_price', m, t as (k: string) => string)}</Td>
                            <Td className={num}>{formatMetric('price_change_pct', m, t as (k: string) => string)}</Td>
                            <Td className={num}>{formatMetric('supply_qtl_per_day', m, t as (k: string) => string)}</Td>
                            <Td className={num}>{formatMetric('estimated_demand_qtl_per_day', m, t as (k: string) => string)}</Td>
                            {showDetails && <Td className={num}>{formatMetric('arrival_ratio', m, t as (k: string) => string)}</Td>}
                            {showDetails && <Td className={num}>{formatMetric('volatility_cv_pct', m, t as (k: string) => string)}</Td>}
                            {showDetails && <Td className={num}>{formatMetric('supply_share_in_state_pct', m, t as (k: string) => string)}</Td>}
                            {showDetails && <Td className="text-xs">{t(`signals.demandBasis.${m.demand_basis}`)}</Td>}
                          </tr>
                        ))}
                      </tbody>
                    </Table>
                  </div>
                  <p className="text-muted-foreground mt-2 text-xs">{t('signals.estimatedNote')}</p>
                </Section>
              )}

              <Section icon={<BookOpen className="size-5" />} title={t('signals.howTitle')}>
                <ul className="flex list-disc flex-col gap-1 pl-5 text-sm">
                  <li>{t('signals.how.windows', { recent: d.rules.recent_days, baseline: d.rules.baseline_days })}</li>
                  <li>{t('signals.how.supply', { high: d.rules.excess_arrival_ratio, low: d.rules.shortage_arrival_ratio })}</li>
                  <li>{t('signals.how.price', { pct: d.rules.price_move_pct, z: d.rules.zscore_threshold })}</li>
                  <li>{t('signals.how.volatility', { cv: d.rules.volatility_cv_pct })}</li>
                  <li>{t('signals.how.demand')}</li>
                  <li>{t('signals.how.stale', { days: d.rules.max_data_age_days })}</li>
                </ul>
                <p className="text-muted-foreground mt-2 text-xs">{t('signals.how.rulesLink')}</p>
              </Section>
            </>
          )
        }}
      </QueryView>
    </div>
  )
}
