import { useState } from 'react'
import { LocateFixed, MapPin } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { Popover } from '@/components/ui/popover'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api, describeError } from '@/lib/api'
import { haversineKm } from '@/lib/geo'

const selectCls =
  'border-input bg-white h-10 w-full rounded-lg border px-2 text-sm outline-none focus-visible:ring-[3px] focus-visible:ring-ring/40 disabled:opacity-50'
const NEARBY_KM = 150

/** India → State → District → Mandi, plus PIN code and (with permission) nearby-mandi lookup. */
export function LocationSelector() {
  const { t } = useTranslation()
  const { regions, location, setLocation, clearLocation, regionName } = useMarket()
  const [pin, setPin] = useState('')
  const [msg, setMsg] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const districts = useApiQuery(location.state_code ? () => api.districts(location.state_code!) : null, [location.state_code])
  const mandis = useApiQuery(
    location.state_code ? () => api.mandis({ state_code: location.state_code, district: location.district, limit: 500 }) : null,
    [location.state_code, location.district],
  )
  const label = location.market_name || location.district || regionName(location.state_code) || t('location.allIndia')

  const findPin = async () => {
    if (!/^[1-9][0-9]{5}$/.test(pin)) {
      setMsg(t('location.pinInvalid'))
      return
    }
    setBusy(true)
    setMsg(null)
    try {
      const r = await api.pincode(pin)
      setLocation({ state_code: r.state_code, district: r.district, market_key: null, market_name: null })
      setMsg(t('location.pinFound', { district: r.district, state: r.state }))
    } catch (err) {
      const e = describeError(err)
      setMsg(e.code === 'source_not_configured' ? t('location.pinNeedsKey') : (t as unknown as (k: string, p?: object) => string)(e.key, e.params ?? {}))
    } finally {
      setBusy(false)
    }
  }

  const findNearby = () => {
    if (!('geolocation' in navigator)) {
      setMsg(t('location.geoUnsupported'))
      return
    }
    setBusy(true)
    setMsg(null)
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          const me = { lat: pos.coords.latitude, lon: pos.coords.longitude }
          const { mandis: all } = await api.mandis({ limit: 2000 })
          const near = all
            .filter((m) => m.lat !== null && m.lon !== null)
            .map((m) => ({ m, km: haversineKm(me, { lat: m.lat!, lon: m.lon! }) }))
            .sort((a, b) => a.km - b.km)[0]
          if (near && near.km <= NEARBY_KM) {
            setLocation({ state_code: near.m.state_code, district: near.m.district, market_key: near.m.key, market_name: near.m.name })
            setMsg(t('location.nearbyFound', { market: near.m.name, km: Math.round(near.km) }))
          } else setMsg(t('location.noNearby'))
        } catch {
          setMsg(t('errors.network'))
        } finally {
          setBusy(false)
        }
      },
      () => {
        setBusy(false)
        setMsg(t('location.geoDenied'))
      },
      { timeout: 15000, maximumAge: 600000 },
    )
  }

  const states = regions.filter((r) => r.type === 'state')
  const uts = regions.filter((r) => r.type === 'ut')
  return (
    <Popover
      label={t('location.title')}
      align="start"
      trigger={
        <>
          <MapPin className="size-4 shrink-0" aria-hidden />
          <span className="max-w-[9rem] truncate text-sm font-medium sm:max-w-[12rem]">{label}</span>
        </>
      }
    >
      {(close) => (
        <div className="flex flex-col gap-2.5 text-sm">
          <h2 className="font-semibold">{t('location.title')}</h2>
          <label className="flex flex-col gap-1">
            <span className="text-muted-foreground text-xs">{t('location.state')}</span>
            <select
              className={selectCls}
              value={location.state_code ?? ''}
              onChange={(e) => setLocation({ state_code: e.target.value || null, district: null, market_key: null, market_name: null })}
            >
              <option value="">{t('location.allIndia')}</option>
              <optgroup label={t('location.states')}>
                {states.map((r) => (
                  <option key={r.code} value={r.code}>
                    {r.name}
                    {r.markets ? ` (${r.markets})` : ''}
                  </option>
                ))}
              </optgroup>
              <optgroup label={t('location.uts')}>
                {uts.map((r) => (
                  <option key={r.code} value={r.code}>
                    {r.name}
                    {r.markets ? ` (${r.markets})` : ''}
                  </option>
                ))}
              </optgroup>
            </select>
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-muted-foreground text-xs">{t('location.district')}</span>
            <select
              className={selectCls}
              disabled={!location.state_code}
              value={location.district ?? ''}
              onChange={(e) => setLocation({ district: e.target.value || null, market_key: null, market_name: null })}
            >
              <option value="">{t('location.allDistricts')}</option>
              {districts.data?.districts.map((d) => (
                <option key={d.name} value={d.name}>
                  {d.name} ({d.markets})
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-muted-foreground text-xs">{t('location.mandi')}</span>
            <select
              className={selectCls}
              disabled={!location.state_code}
              value={location.market_key ?? ''}
              onChange={(e) => {
                const m = mandis.data?.mandis.find((x) => x.key === e.target.value)
                setLocation(m ? { market_key: m.key, market_name: m.name, district: m.district } : { market_key: null, market_name: null })
              }}
            >
              <option value="">{t('location.allMandis')}</option>
              {mandis.data?.mandis.map((m) => (
                <option key={m.key} value={m.key}>
                  {m.name}
                </option>
              ))}
            </select>
          </label>
          {location.state_code && districts.data && districts.data.districts.length === 0 && (
            <p className="text-muted-foreground text-xs">{t('location.noMandisYet')}</p>
          )}
          <div className="flex gap-2">
            <label className="flex-1">
              <span className="sr-only">{t('location.pin')}</span>
              <input
                inputMode="numeric"
                maxLength={6}
                placeholder={t('location.pin')}
                value={pin}
                onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))}
                className={selectCls}
              />
            </label>
            <Button variant="outline" size="sm" className="h-10" disabled={busy} onClick={() => void findPin()}>
              {t('location.find')}
            </Button>
          </div>
          <Button variant="outline" size="sm" className="h-10" disabled={busy} onClick={findNearby}>
            <LocateFixed /> {t('location.nearby')}
          </Button>
          {msg && (
            <p role="status" className="bg-muted rounded-lg p-2 text-xs">
              {msg}
            </p>
          )}
          <div className="flex justify-between gap-2 border-t pt-2">
            <Button variant="ghost" size="sm" onClick={() => clearLocation()}>
              {t('location.allIndia')}
            </Button>
            <Button size="sm" onClick={close}>
              {t('common.done')}
            </Button>
          </div>
        </div>
      )}
    </Popover>
  )
}
