import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Store } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { EmptyState } from '@/components/common/StateViews'
import { CropAreaFilters, uniqueMandis, useCropArea } from '@/components/market/CropArea'
import { FreshnessBadge, SourceLine } from '@/components/market/HubBits'
import { NetRevenuePanel } from '@/components/market/MarketPanels'
import { Button } from '@/components/ui/button'
import { useMarket } from '@/context/MarketContext'
import { formatCurrency } from '@/lib/format'
import { loadPreferences } from '@/lib/preferences'
import { cn } from '@/lib/utils'

const MAX_MARKETS = 12
const DEFAULT_MARKETS = 6

/** Where to sell: rank mandis that reported this crop by what the farmer keeps after costs. */
export function BestMarketPage() {
  const { t } = useTranslation()
  const { cropName } = useMarket()
  const ca = useCropArea()
  const { cropId, prices } = ca
  const mandis = useMemo(() => uniqueMandis(prices.data?.rows ?? []), [prices.data])
  const [picked, setPicked] = useState<string[] | null>(null)
  // Until the farmer changes the choice, compare the mandis with the highest reported prices.
  const chosen = picked ?? mandis.slice(0, DEFAULT_MARKETS).map((m) => m.market_key)
  const toggle = (key: string) =>
    setPicked((cur) => {
      const base = cur ?? chosen
      return base.includes(key) ? base.filter((k) => k !== key) : base.length >= MAX_MARKETS ? base : [...base, key]
    })
  const rows = mandis.filter((m) => chosen.includes(m.market_key))

  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="bestMarket" />
      <CropAreaFilters idPrefix="bm" {...ca} setCrop={(c) => (ca.setCrop(c), setPicked(null))} setArea={(a) => (ca.setArea(a), setPicked(null))} />
      {!cropId ? (
        <EmptyState title={t('bestMarket.chooseCrop')} description={t('bestMarket.chooseCropHint')} />
      ) : (
        <QueryView q={prices}>
          {(d) =>
            mandis.length === 0 ? (
              <EmptyState title={t('bestMarket.noPrices', { crop: cropName(cropId) })} description={t('bestMarket.noPricesHint')}>
                <Button asChild variant="outline">
                  <Link to="/data-sources">{t('nav.items.dataSources.label')}</Link>
                </Button>
              </EmptyState>
            ) : (
              <>
                <Section
                  icon={<Store className="size-5" />}
                  title={t('bestMarket.pickTitle', { crop: cropName(cropId) })}
                  subtitle={t('bestMarket.pickSubtitle', { max: MAX_MARKETS })}
                  actions={<FreshnessBadge f={d.summary.freshness} />}
                >
                  <div className="flex flex-wrap gap-2">
                    {mandis.slice(0, 60).map((m) => {
                      const on = chosen.includes(m.market_key)
                      return (
                        <button
                          key={m.market_key}
                          type="button"
                          aria-pressed={on}
                          onClick={() => toggle(m.market_key)}
                          disabled={!on && chosen.length >= MAX_MARKETS}
                          className={cn(
                            'focus-visible:ring-ring rounded-xl border px-3 py-2 text-left text-sm transition-colors focus-visible:ring-2 focus-visible:outline-none disabled:opacity-50',
                            on ? 'border-emerald-600 bg-emerald-50 text-emerald-900' : 'border-slate-200 bg-white/70 text-slate-800 hover:bg-white',
                          )}
                        >
                          <span className="font-semibold">{m.market}</span>
                          <span className="text-muted-foreground block text-xs">
                            {m.district}, {m.state} · {formatCurrency(m.modal_price)}
                          </span>
                        </button>
                      )
                    })}
                  </div>
                  {mandis.length > 60 && <p className="text-muted-foreground mt-2 text-xs">{t('bestMarket.narrow', { count: mandis.length })}</p>}
                  <SourceLine sources={d.summary.sources} latest={d.summary.latest_date} />
                </Section>
                {rows.length > 0 ? (
                  <NetRevenuePanel key={`${cropId}|${chosen.join('|')}`} cropId={cropId} rows={rows} defaultQuantity={loadPreferences().usualQuantity} />
                ) : (
                  <EmptyState title={t('bestMarket.pickOne')} />
                )}
              </>
            )
          }
        </QueryView>
      )}
    </div>
  )
}
