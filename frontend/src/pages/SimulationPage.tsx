import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { FlaskConical } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { TrendChart } from '@/components/charts/Charts'
import { ApiErrorView } from '@/components/common/ApiErrorView'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { EmptyState } from '@/components/common/StateViews'
import { CropAreaFilters, uniqueMandis, useCropArea } from '@/components/market/CropArea'
import { DataKindBadge } from '@/components/market/HubBits'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect } from '@/components/ui/native-select'
import { num, Table, Td, Th } from '@/components/ui/table'
import { useMarket } from '@/context/MarketContext'
import { api, describeError, type ApiErrorInfo } from '@/lib/api'
import { formatCurrency, formatDate, formatNumber } from '@/lib/format'
import { loadPreferences } from '@/lib/preferences'
import type { Language } from '@/i18n'
import type { PriceRow, SimulateResult } from '@/types/market'

function SimulationForm({ cropId, mandis }: { cropId: string; mandis: PriceRow[] }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const [market, setMarket] = useState(mandis[0]?.market_key ?? '')
  const [change, setChange] = useState(30)
  const [qty, setQty] = useState(String(loadPreferences().usualQuantity ?? 10))
  const [transport, setTransport] = useState('0')
  const [other, setOther] = useState('0')
  const [flex, setFlex] = useState('0.5')
  const [result, setResult] = useState<SimulateResult | null>(null)
  const [error, setError] = useState<ApiErrorInfo | null>(null)
  const [busy, setBusy] = useState(false)
  const valid = !!market && Number(qty) > 0 && Number(transport) >= 0 && Number(other) >= 0 && Number(flex) >= 0 && Number(flex) <= 3

  const seq = useRef(0)
  async function run() {
    const mine = ++seq.current
    setBusy(true)
    setError(null)
    try {
      const r = await api.marketSimulate({
          crop_id: cropId,
          market_key: market,
          arrival_change_pct: change,
          quantity_qtl: Number(qty),
          transport_cost_per_qtl: Number(transport),
          other_expenses_per_qtl: Number(other),
          assumed_flexibility: Number(flex),
        })
      if (mine === seq.current) setResult(r)
    } catch (e) {
      if (mine === seq.current) {
        setError(describeError(e))
        setResult(null)
      }
    } finally {
      if (mine === seq.current) setBusy(false)
    }
  }

  // Recalculate shortly after any input changes, so moving the slider updates the result.
  const runRef = useRef(run)
  useLayoutEffect(() => {
    runRef.current = run
  })
  const inputsKey = [market, change, qty, transport, other, flex].join('|')
  useEffect(() => {
    if (!valid) return
    const id = window.setTimeout(() => void runRef.current(), 400)
    return () => window.clearTimeout(id)
  }, [inputsKey, valid])

  const pctLabel = (c: number) => `${c > 0 ? '+' : ''}${c}%`
  // The server's curve is every 10%; the scenario point (also from the server) is merged in so it sits on the line.
  const curve = useMemo(() => {
    if (!result) return []
    const pts = new Map(result.curve.map((c) => [c.arrival_change_pct, c.price]))
    pts.set(result.arrival_change_pct, result.scenario.price)
    return [...pts.entries()].sort((a, b) => a[0] - b[0]).map(([c, v]) => ({ date: pctLabel(c), value: v }))
  }, [result])

  return (
    <Section icon={<FlaskConical className="size-5" />} title={t('simulation.title')} subtitle={t('simulation.subtitle')}>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sim-market">{t('location.mandi')}</Label>
          <NativeSelect id="sim-market" value={market} onChange={(e) => (setMarket(e.target.value), setResult(null))}>
            {mandis.map((m) => (
              <option key={m.market_key} value={m.market_key}>
                {m.market}, {m.state} · {formatCurrency(m.modal_price)}
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="flex flex-col gap-1.5 lg:col-span-2">
          <Label htmlFor="sim-change">{t('simulation.arrivalChange', { pct: `${change > 0 ? '+' : ''}${change}` })}</Label>
          <input
            id="sim-change"
            type="range"
            min={-50}
            max={100}
            step={5}
            value={change}
            onChange={(e) => setChange(Number(e.target.value))}
            className="h-10 accent-[#0f9d6b]"
          />
          <div className="text-muted-foreground flex justify-between text-xs">
            <span>{t('simulation.fewer')}</span>
            <span>{t('simulation.more')}</span>
          </div>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sim-qty">{t('mandi.net.quantity')}</Label>
          <Input id="sim-qty" type="number" inputMode="decimal" min={0} value={qty} onChange={(e) => setQty(e.target.value)} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sim-transport">{t('simulation.transport')}</Label>
          <Input id="sim-transport" type="number" inputMode="decimal" min={0} value={transport} onChange={(e) => setTransport(e.target.value)} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sim-other">{t('mandi.net.other')}</Label>
          <Input id="sim-other" type="number" inputMode="decimal" min={0} value={other} onChange={(e) => setOther(e.target.value)} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="sim-flex">{t('simulation.flexibility')}</Label>
          <Input id="sim-flex" type="number" inputMode="decimal" min={0} max={3} step="0.1" value={flex} onChange={(e) => setFlex(e.target.value)} />
          <span className="text-muted-foreground text-xs">{t('simulation.flexibilityHint')}</span>
        </div>
      </div>
      <Button size="lg" className="mt-4" onClick={run} disabled={!valid || busy}>
        <FlaskConical /> {busy ? t('common.calculating') : t('simulation.run')}
      </Button>
      {error && <ApiErrorView error={error} onRetry={run} />}
      {result && (
        <div className="mt-4 flex flex-col gap-3">
          <p className="rounded-lg bg-violet-50 px-3 py-2 text-sm font-semibold text-violet-900">{t('simulation.label')}</p>
          <Table>
            <thead>
              <tr>
                <Th />
                <Th className={num}>{t('simulation.now')}</Th>
                <Th className={num}>{t('simulation.scenario')}</Th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <Td>{t('simulation.arrivals')}</Td>
                <Td className={num}>{result.base_arrivals_qtl !== null ? `${formatNumber(result.base_arrivals_qtl, 0)} ${t('units.qtl')}` : '—'}</Td>
                <Td className={num}>{result.scenario_arrivals_qtl !== null ? `${formatNumber(result.scenario_arrivals_qtl, 0)} ${t('units.qtl')}` : '—'}</Td>
              </tr>
              <tr>
                <Td>{t('simulation.price')}</Td>
                <Td className={num}>{formatCurrency(result.baseline.price)}</Td>
                <Td className={`${num} font-bold`}>
                  {formatCurrency(result.scenario.price)}{' '}
                  <span className={result.price_change_pct < 0 ? 'text-red-700' : 'text-emerald-700'}>
                    ({result.price_change_pct > 0 ? '+' : ''}
                    {result.price_change_pct.toFixed(1)}%)
                  </span>
                </Td>
              </tr>
              <tr>
                <Td>{t('mandi.net.net')}</Td>
                <Td className={num}>{formatCurrency(result.baseline.net)}</Td>
                <Td className={`${num} font-bold`}>{formatCurrency(result.scenario.net)}</Td>
              </tr>
            </tbody>
          </Table>
          <p className="text-sm">
            {result.net_change < 0
              ? t('simulation.youLose', { amount: formatCurrency(-result.net_change) })
              : t('simulation.youGain', { amount: formatCurrency(result.net_change) })}
          </p>
          <TrendChart
            data={curve}
            kind="line"
            label={t('simulation.curve')}
            name={t('simulation.price')}
            height={240}
            categoryAxis
            marks={[
              { x: pctLabel(0), label: t('simulation.now'), color: '#475569' },
              ...(result.arrival_change_pct !== 0 ? [{ x: pctLabel(result.arrival_change_pct), label: t('simulation.scenario'), color: '#7c3aed' }] : []),
            ]}
          />
          <p className="text-muted-foreground text-xs">
            {result.flexibility_basis === 'estimated_from_history'
              ? t('simulation.basisEstimated', { flex: result.flexibility, points: result.estimate.points, r2: result.estimate.r2 ?? 0 })
              : t('simulation.basisAssumed', {
                  flex: result.flexibility,
                  reason: t(`simulation.reasons.${result.estimate.reason ?? 'too_few_arrival_days'}` as 'simulation.reasons.too_few_arrival_days', {
                    points: result.estimate.points,
                  }),
                })}{' '}
            {t('simulation.lastReport', { variety: result.variety, date: formatDate(result.last_date, lang) })}
          </p>
          <DataKindBadge kinds={result.data_kinds} className="self-start" />
        </div>
      )}
    </Section>
  )
}

/** What-if: how the price in one mandi could move if arrivals change. Output is always labelled SIMULATED. */
export function SimulationPage() {
  const { t } = useTranslation()
  const { cropName } = useMarket()
  const ca = useCropArea()
  const { cropId, prices } = ca
  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="simulation" />
      <CropAreaFilters idPrefix="sim" {...ca} />
      {!cropId ? (
        <EmptyState title={t('bestMarket.chooseCrop')} description={t('simulation.chooseCropHint')} />
      ) : (
        <QueryView q={prices}>
          {(d) => {
            const mandis = uniqueMandis(d.rows).slice(0, 80)
            return mandis.length ? (
              <SimulationForm key={`${cropId}|${mandis[0].market_key}`} cropId={cropId} mandis={mandis} />
            ) : (
              <EmptyState title={t('bestMarket.noPrices', { crop: cropName(cropId) })} description={t('bestMarket.noPricesHint')}>
                <Button asChild variant="outline">
                  <Link to="/data-sources">{t('nav.items.dataSources.label')}</Link>
                </Button>
              </EmptyState>
            )
          }}
        </QueryView>
      )}
    </div>
  )
}
