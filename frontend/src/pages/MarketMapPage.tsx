import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import L from 'leaflet'
import { List, Map as MapIcon } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { num, Table, Td, Th } from '@/components/ui/table'
import { findNavItem } from '@/config/navigation'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api } from '@/lib/api'
import { formatDate, formatNumber } from '@/lib/format'
import type { Language } from '@/i18n'
import type { Mandi, Region } from '@/types/market'

const INDIA_CENTER: L.LatLngTuple = [22.5, 80]

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)

/**
 * Leaflet map. State circles sit on the state capital's real coordinates and summarise the
 * state's records (they are not market locations). Mandi dots are drawn only for markets whose
 * coordinates are known; nothing is placed at an invented position.
 */
function IndiaMap({ regions, mandis, onState }: { regions: Region[]; mandis: Mandi[]; onState: (code: string) => void }) {
  const { t } = useTranslation()
  const el = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map | null>(null)
  const layer = useRef<L.LayerGroup | null>(null)

  useEffect(() => {
    if (!el.current || map.current) return
    const m = L.map(el.current, { center: INDIA_CENTER, zoom: 4, minZoom: 3, maxZoom: 12, scrollWheelZoom: false })
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(m)
    layer.current = L.layerGroup().addTo(m)
    map.current = m
    return () => {
      m.remove()
      map.current = null
    }
  }, [])

  useEffect(() => {
    const g = layer.current
    if (!g) return
    g.clearLayers()
    const maxMarkets = Math.max(1, ...regions.map((r) => r.markets))
    for (const r of regions) {
      const has = r.markets > 0
      const c = L.circleMarker([r.lat, r.lon], {
        radius: has ? 6 + 14 * Math.sqrt(r.markets / maxMarkets) : 4,
        color: '#ffffff',
        weight: 2,
        fillColor: has ? '#0f9d6b' : '#94a3b8',
        fillOpacity: has ? 0.75 : 0.5,
      })
      c.bindTooltip(
        `<strong>${esc(r.name)}</strong><br/>${esc(t('map.stateTooltip', { markets: r.markets, districts: r.districts }))}<br/><em>${esc(t('map.capitalNote', { capital: r.capital }))}</em>`,
      )
      c.on('click', () => onState(r.code))
      c.addTo(g)
    }
    for (const m of mandis) {
      if (m.lat === null || m.lon === null) continue
      L.circleMarker([m.lat, m.lon], { radius: 5, color: '#ffffff', weight: 2, fillColor: '#2563eb', fillOpacity: 0.9 })
        .bindTooltip(`<strong>${esc(m.name)}</strong><br/>${esc(m.district)}, ${esc(m.state)}<br/><em>${esc(t(`map.precision.${m.coord_precision ?? 'unknown'}` as 'map.precision.unknown'))}</em>`)
        .addTo(g)
    }
  }, [regions, mandis, onState, t])

  return <div ref={el} className="h-[420px] w-full overflow-hidden rounded-xl sm:h-[520px]" role="region" aria-label={t('map.title')} />
}

export function MarketMapPage() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const navigate = useNavigate()
  const { regions, dataVersion, setLocation } = useMarket()
  const [state, setState] = useState<string | null>(null)
  const [q, setQ] = useState('')
  const mandis = useApiQuery(() => api.mandis({ state_code: state, q: q.trim() || undefined, limit: 500 }), [state, q, dataVersion])
  const located = useMemo(() => (mandis.data?.mandis ?? []).filter((m) => m.lat !== null), [mandis.data])
  const withData = regions.filter((r) => r.markets > 0).length

  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="marketMap" />
      <Section
        icon={<MapIcon className="size-5" />}
        title={t('map.title')}
        subtitle={t('map.subtitle', { withData, total: regions.length })}
      >
        <IndiaMap regions={regions} mandis={located} onState={setState} />
        <div className="text-muted-foreground mt-3 flex flex-wrap gap-4 text-xs">
          <span className="flex items-center gap-1.5">
            <span className="inline-block size-3 rounded-full bg-[#0f9d6b]" /> {t('map.legend.state')}
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block size-3 rounded-full bg-[#94a3b8]" /> {t('map.legend.noData')}
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block size-3 rounded-full bg-[#2563eb]" /> {t('map.legend.mandi')}
          </span>
        </div>
        <p className="text-muted-foreground mt-2 text-xs">{t('map.coordsNote')}</p>
      </Section>

      <Section
        icon={<List className="size-5" />}
        title={state ? t('map.directoryIn', { state: regions.find((r) => r.code === state)?.name ?? state }) : t('map.directory')}
        subtitle={t('map.directorySubtitle')}
        actions={
          state ? (
            <button type="button" className="text-primary text-sm font-semibold underline" onClick={() => setState(null)}>
              {t('location.allIndia')}
            </button>
          ) : null
        }
      >
        <div className="mb-3 flex max-w-md flex-col gap-1.5">
          <Label htmlFor="map-q">{t('map.searchLabel')}</Label>
          <Input id="map-q" value={q} maxLength={60} placeholder={t('map.searchPlaceholder')} onChange={(e) => setQ(e.target.value)} />
        </div>
        <QueryView q={mandis}>
          {(d) =>
            d.mandis.length === 0 ? (
              <p className="text-muted-foreground text-sm">{t('location.noMandisYet')}</p>
            ) : (
              <div className="max-h-[28rem] overflow-auto">
                <Table>
                  <thead className="sticky top-0 bg-white">
                    <tr>
                      <Th>{t('location.mandi')}</Th>
                      <Th>{t('location.district')}</Th>
                      <Th>{t('location.state')}</Th>
                      <Th className={num}>{t('map.records')}</Th>
                      <Th>{t('map.lastReported')}</Th>
                      <Th>
                        <span className="sr-only">{t('map.actions')}</span>
                      </Th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.mandis.map((m) => (
                      <tr key={m.key}>
                        <Td className="font-medium">{m.name}</Td>
                        <Td>{m.district}</Td>
                        <Td>{m.state}</Td>
                        <Td className={num}>{formatNumber(m.record_count)}</Td>
                        <Td>{m.last_reported ? formatDate(m.last_reported, lang) : '—'}</Td>
                        <Td>
                          <div className="flex gap-2 whitespace-nowrap">
                            <button
                              type="button"
                              className="text-primary text-sm font-semibold underline"
                              onClick={() =>
                                navigate(
                                  `${findNavItem('mandiPrices').path}?${new URLSearchParams({ market: m.key, state: m.state_code ?? '', district: m.district })}`,
                                )
                              }
                            >
                              {t('map.viewPrices')}
                            </button>
                            <button
                              type="button"
                              className="text-primary text-sm font-semibold underline"
                              onClick={() => setLocation({ state_code: m.state_code, district: m.district, market_key: m.key, market_name: m.name })}
                            >
                              {t('map.setMine')}
                            </button>
                          </div>
                        </Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
                {d.count > d.mandis.length && <p className="text-muted-foreground mt-2 text-xs">{t('map.more', { shown: d.mandis.length, total: d.count })}</p>}
              </div>
            )
          }
        </QueryView>
      </Section>
    </div>
  )
}
