import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AlertTriangle, BarChart3, Table2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { StateRangeChart } from '@/components/charts/Charts'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { EmptyOrNoData } from '@/components/common/NoDataYet'
import { AreaPicker, CropSelect, DataKindBadge, FreshnessBadge, SourceLine, type AreaValue } from '@/components/market/HubBits'
import { ForecastPanel, HistoryPanel, NetRevenuePanel } from '@/components/market/MarketPanels'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect } from '@/components/ui/native-select'
import { num, Table, Td, Th } from '@/components/ui/table'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api } from '@/lib/api'
import { formatCurrency, formatDate, formatNumber } from '@/lib/format'
import type { Language } from '@/i18n'

const MAX_SELECTED = 6

export function MandiPricesPage() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const { location, dataVersion, cropName } = useMarket()
  const [params, setParams] = useSearchParams()
  const cropId = params.get('crop')
  const [area, setArea] = useState<AreaValue>({ state_code: location.state_code, district: location.district, market_key: location.market_key })
  const [variety, setVariety] = useState<string>('')
  const [on, setOn] = useState<string>('')
  const [selected, setSelected] = useState<string[]>([])

  // Follow the location chosen in the header (or via search).
  useEffect(() => {
    setArea({ state_code: location.state_code, district: location.district, market_key: location.market_key })
  }, [location.state_code, location.district, location.market_key])

  // A mandi linked from the map (?market=…&state=…&district=…) narrows the table to that mandi.
  const linkedMarket = params.get('market')
  const linkedState = params.get('state')
  const linkedDistrict = params.get('district')
  useEffect(() => {
    if (linkedMarket) setArea({ state_code: linkedState, district: linkedDistrict, market_key: linkedMarket })
  }, [linkedMarket, linkedState, linkedDistrict])

  const setCrop = (c: string | null) => {
    const next = new URLSearchParams(params)
    if (c) next.set('crop', c)
    else next.delete('crop')
    setParams(next, { replace: true })
    setVariety('')
    setSelected([])
  }

  const crop = useApiQuery(cropId ? () => api.crop(cropId) : null, [cropId, dataVersion])
  const prices = useApiQuery(
    () => api.marketPrices({ crop_id: cropId, ...area, variety: variety || null, on: on || null, limit: 300 }),
    [cropId, area.state_code, area.district, area.market_key, variety, on, dataVersion],
  )
  const rows = prices.data?.rows ?? []
  const names = Object.fromEntries(rows.map((r) => [r.market_key, r.market]))
  const selectedRows = rows.filter((r) => selected.includes(r.market_key))
  // Linked from the dashboard's "Compare net returns": preselect the top 3 markets once.
  const wantCompare = params.get('compare') === '1'
  const topKeys = [...new Set(rows.map((r) => r.market_key))].slice(0, 3).join('|')
  useEffect(() => {
    if (wantCompare && topKeys) {
      setSelected(topKeys.split('|'))
      const next = new URLSearchParams(params)
      next.delete('compare')
      setParams(next, { replace: true })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wantCompare, topKeys])
  const toggle = (key: string) =>
    setSelected((s) => (s.includes(key) ? s.filter((k) => k !== key) : s.length >= MAX_SELECTED ? s : [...s, key]))

  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="mandiPrices" />
      <div className="glass grid gap-3 rounded-2xl p-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="mp-crop">{t('filters.crop')}</Label>
          <CropSelect id="mp-crop" value={cropId} onChange={setCrop} allowAll />
        </div>
        <AreaPicker idPrefix="mp" value={area} onChange={(v) => (setArea(v), setSelected([]))} />
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="mp-variety">{t('filters.variety')}</Label>
          <NativeSelect id="mp-variety" value={variety} disabled={!cropId} onChange={(e) => setVariety(e.target.value)}>
            <option value="">{t('filters.allVarieties')}</option>
            {(crop.data?.varieties ?? []).map((v) => (
              <option key={v.name} value={v.name}>
                {v.name}
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="mp-date">{t('filters.date')}</Label>
          <Input id="mp-date" type="date" value={on} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setOn(e.target.value)} />
        </div>
      </div>

      {cropId && prices.data?.by_state && prices.data.by_state.length > 1 && (
        <Section
          icon={<BarChart3 className="size-5" />}
          title={t('mandi.byState.title', { crop: cropName(cropId) })}
          subtitle={t('mandi.byState.subtitle')}
        >
          <StateRangeChart rows={prices.data.by_state} label={t('mandi.byState.title', { crop: cropName(cropId) })} />
        </Section>
      )}

      <Section
        icon={<Table2 className="size-5" />}
        title={cropId ? t('mandi.table.titleCrop', { crop: cropName(cropId) }) : t('mandi.table.title')}
        subtitle={on ? t('mandi.table.onDate', { date: formatDate(on, lang) }) : t('mandi.table.subtitle')}
        actions={prices.data ? <FreshnessBadge f={prices.data.summary.freshness} /> : null}
      >
        <QueryView q={prices}>
          {(d) =>
            d.rows.length === 0 ? (
              <EmptyOrNoData title={t('mandi.table.emptyTitle')} description={t('mandi.table.emptyDescription')} />
            ) : (
              <>
                {cropId && <p className="text-muted-foreground mb-2 text-sm">{t('mandi.table.selectHint', { max: MAX_SELECTED })}</p>}
                <div className="max-h-[32rem] overflow-auto">
                  <Table>
                    <thead className="sticky top-0 bg-white">
                      <tr>
                        {cropId && <Th className="w-10"><span className="sr-only">{t('mandi.table.select')}</span></Th>}
                        <Th>{t('location.mandi')}</Th>
                        {!cropId && <Th>{t('filters.crop')}</Th>}
                        <Th>{t('filters.variety')}</Th>
                        <Th className={num}>{t('mandi.table.min')}</Th>
                        <Th className={num}>{t('mandi.table.max')}</Th>
                        <Th className={num}>{t('mandi.table.modal')}</Th>
                        <Th className={num}>{t('mandi.table.arrivals')}</Th>
                        <Th>{t('mandi.table.date')}</Th>
                      </tr>
                    </thead>
                    <tbody>
                      {d.rows.map((r) => (
                        <tr key={`${r.market_key}-${r.commodity}-${r.variety}-${r.grade}`}>
                          {cropId && (
                            <Td>
                              <input
                                type="checkbox"
                                className="size-5 accent-[#0f9d6b]"
                                aria-label={t('mandi.table.selectMarket', { market: r.market })}
                                checked={selected.includes(r.market_key)}
                                disabled={!selected.includes(r.market_key) && selected.length >= MAX_SELECTED}
                                onChange={() => toggle(r.market_key)}
                              />
                            </Td>
                          )}
                          <Td>
                            <div className="font-medium">{r.market}</div>
                            <div className="text-muted-foreground text-xs">
                              {r.district}, {r.state}
                            </div>
                          </Td>
                          {!cropId && <Td>{r.crop_id ? cropName(r.crop_id) : r.commodity}</Td>}
                          <Td>
                            {r.variety}
                            {r.grade && r.grade !== 'FAQ' ? <span className="text-muted-foreground text-xs"> · {r.grade}</span> : null}
                          </Td>
                          <Td className={num}>{r.min_price !== null ? formatCurrency(r.min_price) : '—'}</Td>
                          <Td className={num}>{r.max_price !== null ? formatCurrency(r.max_price) : '—'}</Td>
                          <Td className={`${num} font-bold`}>
                            {formatCurrency(r.modal_price)}
                            {r.price_flag && (
                              <span className="mt-1 flex items-center justify-end gap-1 text-xs font-medium text-amber-800">
                                <AlertTriangle className="size-3.5 shrink-0" aria-hidden />
                                {t(r.price_flag === 'unusual_high' ? 'mandi.table.unusualHigh' : 'mandi.table.unusualLow')}
                              </span>
                            )}
                          </Td>
                          <Td className={num}>{r.arrival_qtl !== null ? `${formatNumber(r.arrival_qtl, 1)} ${t('units.qtl')}` : '—'}</Td>
                          <Td>
                            <div className="flex flex-col items-start gap-1">
                              <span className="text-sm whitespace-nowrap">{formatDate(r.date, lang)}</span>
                              <FreshnessBadge f={r.freshness} />
                              {r.data_kind === 'synthetic' && <DataKindBadge kinds={['synthetic']} />}
                            </div>
                          </Td>
                        </tr>
                      ))}
                    </tbody>
                  </Table>
                </div>
                {!!d.unusual_prices && (
                  <p className="mt-2 flex items-start gap-1.5 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
                    <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
                    {t('mandi.table.unusualNote', { count: d.unusual_prices })}
                  </p>
                )}
                <p className="text-muted-foreground mt-2 text-xs">
                  {t('mandi.table.units')} {d.total > d.rows.length ? t('mandi.table.truncated', { shown: d.rows.length, total: d.total }) : ''}
                </p>
                <SourceLine sources={d.summary.sources} latest={d.summary.latest_date} />
              </>
            )
          }
        </QueryView>
      </Section>

      {cropId && selected.length > 0 && (
        <HistoryPanel
          cropId={cropId}
          keys={selected}
          names={names}
          loadFor={
            selectedRows[0]
              ? { stateCode: selectedRows[0].state_code, stateName: selectedRows[0].state, marketKey: selectedRows[0].market_key, marketName: selectedRows[0].market }
              : undefined
          }
        />
      )}
      {cropId && selectedRows.length > 0 && <NetRevenuePanel key={selected.join('|')} cropId={cropId} rows={selectedRows} />}
      {cropId && rows.length > 0 && <ForecastPanel cropId={cropId} rows={selectedRows.length ? selectedRows : rows.slice(0, 20)} />}
      {cropId && rows.length > 0 && selected.length === 0 && (
        <Button variant="outline" className="self-start" onClick={() => setSelected([...new Set(rows.map((r) => r.market_key))].slice(0, 3))}>
          {t('mandi.table.compareTop')}
        </Button>
      )}
    </div>
  )
}
