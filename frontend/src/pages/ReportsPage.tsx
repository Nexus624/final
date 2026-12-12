import { Link } from 'react-router-dom'
import { Download, FileText, Printer, Siren } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { StateRangeChart } from '@/components/charts/Charts'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { StatCard } from '@/components/common/StatCard'
import { EmptyState } from '@/components/common/StateViews'
import { CropAreaFilters, uniqueMandis, useCropArea } from '@/components/market/CropArea'
import { DataKindBadge, FreshnessBadge, SourceLine } from '@/components/market/HubBits'
import { PrintReport } from '@/components/market/PrintReport'
import { SignalCard } from '@/components/market/SignalCard'
import { Button } from '@/components/ui/button'
import { num, Table, Td, Th } from '@/components/ui/table'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api } from '@/lib/api'
import { formatCurrency, formatDate, formatNumber } from '@/lib/format'
import type { Language } from '@/i18n'
import type { PriceRow } from '@/types/market'

const CSV_COLUMNS: (keyof PriceRow)[] = [
  'state',
  'district',
  'market',
  'commodity',
  'variety',
  'grade',
  'date',
  'min_price',
  'max_price',
  'modal_price',
  'arrival_qtl',
  'price_unit',
  'source',
  'data_kind',
]

function csvCell(v: unknown): string {
  const s = v === null || v === undefined ? '' : String(v)
  // Quote everything; neutralise spreadsheet formulas.
  const safe = /^[=+\-@]/.test(s) ? `'${s}` : s
  return `"${safe.replace(/"/g, '""')}"`
}

function downloadCsv(rows: PriceRow[], name: string) {
  const text = [CSV_COLUMNS.join(','), ...rows.map((r) => CSV_COLUMNS.map((c) => csvCell(r[c])).join(','))].join('\r\n')
  const url = URL.createObjectURL(new Blob(['﻿', text], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  URL.revokeObjectURL(url)
}

/** Printable market report for one crop in an area: prices in every mandi, spread and alerts. */
export function ReportsPage() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const { cropName, regionName, dataVersion } = useMarket()
  const ca = useCropArea()
  const { cropId, prices, area } = ca
  const signals = useApiQuery(
    cropId ? () => api.marketSignals({ crop_id: cropId, state_code: area.state_code, district: area.district }) : null,
    [cropId, area.state_code, area.district, dataVersion],
  )
  const areaName = area.district ? `${area.district}, ${regionName(area.state_code)}` : area.state_code ? regionName(area.state_code) : t('location.allIndia')

  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="reports" />
      <div className="print:hidden">
        <CropAreaFilters idPrefix="rp" {...ca} />
      </div>
      {!cropId ? (
        <EmptyState title={t('bestMarket.chooseCrop')} description={t('reports.chooseCropHint')} />
      ) : (
        <QueryView q={prices}>
          {(d) => {
            const mandis = uniqueMandis(d.rows)
            if (!mandis.length)
              return (
                <EmptyState title={t('bestMarket.noPrices', { crop: cropName(cropId) })} description={t('bestMarket.noPricesHint')}>
                  <Button asChild variant="outline">
                    <Link to="/data-sources">{t('nav.items.dataSources.label')}</Link>
                  </Button>
                </EmptyState>
              )
            // Prices flagged as unusual (over 10x off the day's median) stay in the table but
            // are left out of the summary figures, so one source error cannot distort them.
            const usual = mandis.filter((m) => !m.price_flag)
            const basis = usual.length ? usual : mandis
            const modal = basis.map((m) => m.modal_price)
            const avg = modal.reduce((a, b) => a + b, 0) / modal.length
            const hi = basis.reduce((a, b) => (b.modal_price > a.modal_price ? b : a))
            const lo = basis.reduce((a, b) => (b.modal_price < a.modal_price ? b : a))
            const fileName = `${cropId}-${(area.district ?? area.state_code ?? 'india').toLowerCase().replace(/[^a-z0-9]+/g, '-')}-report.csv`
            return (
              <>
                <PrintReport cropId={cropId} areaName={areaName} data={d} mandis={mandis} stats={{ avg, hi, lo }} alerts={signals.data?.alerts ?? null} />
                <Section
                  icon={<FileText className="size-5" />}
                  title={t('reports.title', { crop: cropName(cropId), area: areaName })}
                  subtitle={t('reports.generated', { date: formatDate(new Date().toISOString().slice(0, 10), lang) })}
                  actions={
                    <div className="flex flex-wrap gap-2 print:hidden">
                      <Button variant="outline" onClick={() => window.print()}>
                        <Printer /> {t('reports.print')}
                      </Button>
                      <Button onClick={() => downloadCsv(d.rows, fileName)}>
                        <Download /> {t('reports.csv')}
                      </Button>
                    </div>
                  }
                >
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                    <StatCard label={t('reports.mandis')} value={formatNumber(mandis.length, 0)} hint={<FreshnessBadge f={d.summary.freshness} />} />
                    <StatCard label={t('reports.average')} value={formatCurrency(avg)} hint={t('reports.perQtl')} />
                    <StatCard label={t('reports.highest')} value={formatCurrency(hi.modal_price)} hint={`${hi.market}, ${hi.state}`} />
                    <StatCard label={t('reports.lowest')} value={formatCurrency(lo.modal_price)} hint={`${lo.market}, ${lo.state}`} />
                  </div>
                  {d.by_state && d.by_state.length > 1 && (
                    <div className="mt-4">
                      <h3 className="mb-1 font-semibold">{t('mandi.byState.title', { crop: cropName(cropId) })}</h3>
                      <p className="text-muted-foreground mb-2 text-xs">{t('mandi.byState.subtitle')}</p>
                      <StateRangeChart rows={d.by_state} label={t('mandi.byState.title', { crop: cropName(cropId) })} />
                    </div>
                  )}
                  <div className="mt-4 overflow-x-auto">
                    <Table>
                      <thead>
                        <tr>
                          <Th>{t('location.mandi')}</Th>
                          <Th>{t('filters.variety')}</Th>
                          <Th className={num}>{t('mandi.table.min')}</Th>
                          <Th className={num}>{t('mandi.table.max')}</Th>
                          <Th className={num}>{t('mandi.table.modal')}</Th>
                          <Th className={num}>{t('mandi.table.arrivals')}</Th>
                          <Th>{t('mandi.table.date')}</Th>
                        </tr>
                      </thead>
                      <tbody>
                        {mandis.slice(0, 100).map((r) => (
                          <tr key={r.market_key}>
                            <Td>
                              <div className="font-medium">{r.market}</div>
                              <div className="text-muted-foreground text-xs">
                                {r.district}, {r.state}
                              </div>
                            </Td>
                            <Td>{r.variety}</Td>
                            <Td className={num}>{r.min_price !== null ? formatCurrency(r.min_price) : '—'}</Td>
                            <Td className={num}>{r.max_price !== null ? formatCurrency(r.max_price) : '—'}</Td>
                            <Td className={`${num} font-bold`}>{formatCurrency(r.modal_price)}</Td>
                            <Td className={num}>{r.arrival_qtl !== null ? `${formatNumber(r.arrival_qtl, 1)} ${t('units.qtl')}` : '—'}</Td>
                            <Td className="whitespace-nowrap">{formatDate(r.date, lang)}</Td>
                          </tr>
                        ))}
                      </tbody>
                    </Table>
                  </div>
                  <p className="text-muted-foreground mt-2 text-xs">
                    {t('mandi.table.units')} {mandis.length > 100 ? t('mandi.table.truncated', { shown: 100, total: mandis.length }) : ''}
                  </p>
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <SourceLine sources={d.summary.sources} latest={d.summary.latest_date} />
                    <DataKindBadge kinds={d.summary.data_kinds} />
                  </div>
                </Section>
                <Section icon={<Siren className="size-5" />} title={t('reports.alerts')}>
                  <QueryView q={signals}>
                    {(s) =>
                      s.alerts.length ? (
                        <div className="grid gap-3 md:grid-cols-2">
                          {s.alerts.slice(0, 8).map((a, i) => (
                            <SignalCard key={a.id ?? i} alert={a} compact />
                          ))}
                        </div>
                      ) : (
                        <p className="text-muted-foreground text-sm">{t('reports.noAlerts')}</p>
                      )
                    }
                  </QueryView>
                </Section>
              </>
            )
          }}
        </QueryView>
      )}
    </div>
  )
}
