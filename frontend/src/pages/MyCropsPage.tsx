import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, Search, Sprout, X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { EmptyState } from '@/components/common/StateViews'
import { uniqueMandis } from '@/components/market/CropArea'
import { FreshnessBadge } from '@/components/market/HubBits'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api } from '@/lib/api'
import { formatCurrency } from '@/lib/format'
import { loadPreferences, savePreferences } from '@/lib/preferences'
import { cn } from '@/lib/utils'

const MAX_CROPS = 12

function CropSummary({ cropId, onRemove }: { cropId: string; onRemove: () => void }) {
  const { t } = useTranslation()
  const { cropName, location, regionName, dataVersion } = useMarket()
  const q = useApiQuery(
    () => api.marketPrices({ crop_id: cropId, state_code: location.state_code, district: location.district, limit: 200 }),
    [cropId, location.state_code, location.district, dataVersion],
  )
  const link = (path: string) => `${path}?crop=${encodeURIComponent(cropId)}`
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white/90 p-4 text-slate-900">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="text-lg font-bold">{cropName(cropId)}</h3>
          <p className="text-muted-foreground text-xs">{location.state_code ? regionName(location.state_code) : t('location.allIndia')}</p>
        </div>
        <Button variant="ghost" size="icon" aria-label={t('myCrops.remove', { crop: cropName(cropId) })} onClick={onRemove}>
          <X />
        </Button>
      </div>
      <QueryView q={q}>
        {(d) => {
          const top = uniqueMandis(d.rows).slice(0, 3)
          return top.length ? (
            <div className="flex flex-col gap-1">
              <p className="text-muted-foreground text-xs font-semibold uppercase">{t('myCrops.topPrices')}</p>
              {top.map((m) => (
                <div key={m.market_key} className="flex justify-between gap-2 text-sm">
                  <span className="truncate">
                    {m.market}, {m.district}
                  </span>
                  <span className="font-semibold tabular-nums">{formatCurrency(m.modal_price)}</span>
                </div>
              ))}
              <FreshnessBadge f={d.summary.freshness} className="mt-1 self-start" />
            </div>
          ) : (
            <p className="text-muted-foreground text-sm">{t('myCrops.noPrices')}</p>
          )
        }}
      </QueryView>
      <div className="flex flex-wrap gap-2">
        <Button asChild size="sm">
          <Link to={link('/best-market')}>{t('nav.items.bestMarket.label')}</Link>
        </Button>
        <Button asChild size="sm" variant="outline">
          <Link to={link('/mandi-prices')}>{t('nav.items.mandiPrices.label')}</Link>
        </Button>
        <Button asChild size="sm" variant="outline">
          <Link to={link('/price-prediction')}>{t('nav.items.pricePrediction.label')}</Link>
        </Button>
      </div>
    </div>
  )
}

/** The farmer's crops and usual quantity, stored on this device; used to prefill every page. */
export function MyCropsPage() {
  const { t } = useTranslation()
  const { crops, categories, cropName } = useMarket()
  const [prefs, setPrefs] = useState(loadPreferences)
  const [qty, setQty] = useState(prefs.usualQuantity ? String(prefs.usualQuantity) : '')
  const [search, setSearch] = useState('')
  const [saved, setSaved] = useState(false)

  const update = (crops: string[], usualQuantity = prefs.usualQuantity) => {
    const next = { crops, usualQuantity }
    setPrefs(next)
    savePreferences(next)
    setSaved(true)
  }
  const toggle = (id: string) =>
    update(prefs.crops.includes(id) ? prefs.crops.filter((c) => c !== id) : prefs.crops.length >= MAX_CROPS ? prefs.crops : [...prefs.crops, id])

  const needle = search.trim().toLowerCase()
  const visible = useMemo(
    () =>
      crops.filter(
        (c) => !needle || cropName(c.id).toLowerCase().includes(needle) || Object.values(c.names).some((n) => n && n.toLowerCase().includes(needle)),
      ),
    [crops, needle, cropName],
  )
  const quantity = Number(qty)
  const qtyValid = qty === '' || (quantity > 0 && quantity <= 100_000)

  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="myCrops" />
      {prefs.crops.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {prefs.crops.map((c) => (
            <CropSummary key={c} cropId={c} onRemove={() => toggle(c)} />
          ))}
        </div>
      ) : (
        <EmptyState icon={<Sprout className="size-6" />} title={t('myCrops.emptyTitle')} description={t('myCrops.emptyHint')} />
      )}

      <Section icon={<Sprout className="size-5" />} title={t('myCrops.chooseTitle')} subtitle={t('myCrops.chooseSubtitle', { max: MAX_CROPS })}>
        <div className="grid gap-3 sm:grid-cols-[1fr_14rem]">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="mc-search">{t('myCrops.search')}</Label>
            <div className="relative">
              <Search className="text-muted-foreground pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2" aria-hidden />
              <Input id="mc-search" className="pl-9" value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t('myCrops.searchPlaceholder')} />
            </div>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="mc-qty">{t('myCrops.usualQuantity')}</Label>
            <Input
              id="mc-qty"
              type="number"
              inputMode="decimal"
              min={0}
              value={qty}
              aria-invalid={!qtyValid}
              onChange={(e) => setQty(e.target.value)}
              onBlur={() => qtyValid && update(prefs.crops, qty === '' ? undefined : quantity)}
            />
          </div>
        </div>
        {saved && (
          <p className="mt-2 flex items-center gap-1 text-sm text-emerald-700" role="status">
            <CheckCircle2 className="size-4" /> {t('myCrops.saved')}
          </p>
        )}
        <div className="mt-4 flex flex-col gap-4">
          {categories.map((cat) => {
            const list = visible.filter((c) => c.category === cat).sort((a, b) => cropName(a.id).localeCompare(cropName(b.id)))
            if (!list.length) return null
            return (
              <div key={cat}>
                <h3 className="mb-2 text-sm font-semibold">{t(`categories.${cat}` as 'categories.cereals')}</h3>
                <div className="flex flex-wrap gap-2">
                  {list.map((c) => {
                    const on = prefs.crops.includes(c.id)
                    return (
                      <button
                        key={c.id}
                        type="button"
                        aria-pressed={on}
                        disabled={!on && prefs.crops.length >= MAX_CROPS}
                        onClick={() => toggle(c.id)}
                        className={cn(
                          'focus-visible:ring-ring rounded-full border px-3 py-1.5 text-sm transition-colors focus-visible:ring-2 focus-visible:outline-none disabled:opacity-50',
                          on ? 'border-emerald-600 bg-emerald-600 text-white' : 'border-slate-200 bg-white/70 text-slate-800 hover:bg-white',
                        )}
                      >
                        {cropName(c.id)}
                      </button>
                    )
                  })}
                </div>
              </div>
            )
          })}
          {!visible.length && <p className="text-muted-foreground text-sm">{t('myCrops.noMatch')}</p>}
        </div>
      </Section>
    </div>
  )
}
