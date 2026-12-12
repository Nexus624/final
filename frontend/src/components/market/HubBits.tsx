import { useEffect, useState } from 'react'
import { Clock, FlaskConical, Landmark } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { NativeSelect } from '@/components/ui/native-select'
import { Label } from '@/components/ui/label'
import { useMarket } from '@/context/MarketContext'
import { api } from '@/lib/api'
import { formatDate } from '@/lib/format'
import { cn } from '@/lib/utils'
import type { Language } from '@/i18n'
import type { DataKind, Freshness, Mandi } from '@/types/market'

const FRESH_STYLES: Record<Freshness['status'], string> = {
  live: 'bg-emerald-600 text-white',
  today: 'bg-emerald-100 text-emerald-900 ring-1 ring-emerald-200',
  recent: 'bg-sky-100 text-sky-900 ring-1 ring-sky-200',
  historical: 'bg-amber-100 text-amber-900 ring-1 ring-amber-200',
  unavailable: 'bg-slate-100 text-slate-700 ring-1 ring-slate-200',
}

/** How current a price is. "Live" is only shown when the backend says the record was reported today and fetched in the last few hours. */
export function FreshnessBadge({ f, className }: { f: Freshness | null | undefined; className?: string }) {
  const { t, i18n } = useTranslation()
  const status = f?.status ?? 'unavailable'
  const date = f?.reported_date ? formatDate(f.reported_date, i18n.language as Language) : null
  return (
    <span
      title={t(`freshness.help.${status}`)}
      className={cn('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap', FRESH_STYLES[status], className)}
    >
      <Clock className="size-3" aria-hidden />
      {t(`freshness.${status}`)}
      {date && status !== 'today' && status !== 'live' ? ` · ${date}` : ''}
    </span>
  )
}

/** Official/imported records vs generated demo records. Synthetic data is always labelled. */
export function DataKindBadge({ kinds, className }: { kinds: DataKind[] | null | undefined; className?: string }) {
  const { t } = useTranslation()
  const synthetic = (kinds ?? []).includes('synthetic')
  if (!kinds?.length) return null
  return (
    <span
      title={t(synthetic ? 'dataKind.syntheticHelp' : 'dataKind.observedHelp')}
      className={cn(
        'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ring-1',
        synthetic ? 'bg-fuchsia-100 text-fuchsia-900 ring-fuchsia-200' : 'bg-white text-slate-800 ring-slate-200',
        className,
      )}
    >
      {synthetic ? <FlaskConical className="size-3" aria-hidden /> : <Landmark className="size-3" aria-hidden />}
      {t(synthetic ? 'dataKind.synthetic' : 'dataKind.observed')}
    </span>
  )
}

/** Observed (measured) vs estimated (derived) figure. */
export function BasisBadge({ basis }: { basis: 'observed' | 'estimated' }) {
  const { t } = useTranslation()
  return (
    <span
      title={t(`basis.${basis}Help`)}
      className={cn(
        'inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ring-1',
        basis === 'observed' ? 'bg-emerald-50 text-emerald-800 ring-emerald-200' : 'bg-violet-50 text-violet-800 ring-violet-200',
      )}
    >
      {t(`basis.${basis}`)}
    </span>
  )
}

/** Crop <select>, grouped by category, names in the current language. */
export function CropSelect({
  id,
  value,
  onChange,
  allowAll,
  onlyWithRecords,
}: {
  id: string
  value: string | null
  onChange: (v: string | null) => void
  allowAll?: boolean
  onlyWithRecords?: boolean
}) {
  const { t } = useTranslation()
  const { crops, categories, cropName } = useMarket()
  return (
    <NativeSelect id={id} value={value ?? ''} onChange={(e) => onChange(e.target.value || null)}>
      {allowAll ? <option value="">{t('filters.allCrops')}</option> : <option value="" disabled>{t('filters.chooseCrop')}</option>}
      {categories.map((cat) => {
        const list = crops
          .filter((c) => c.category === cat && (!onlyWithRecords || (c.markets_with_records ?? 0) > 0 || c.id === value))
          .sort((a, b) => cropName(a.id).localeCompare(cropName(b.id)))
        if (!list.length) return null
        return (
          <optgroup key={cat} label={t(`categories.${cat}` as 'categories.cereals')}>
            {list.map((c) => (
              <option key={c.id} value={c.id}>
                {cropName(c.id)}
                {c.markets_with_records ? ` (${c.markets_with_records})` : ''}
              </option>
            ))}
          </optgroup>
        )
      })}
    </NativeSelect>
  )
}

export interface AreaValue {
  state_code: string | null
  district: string | null
  market_key: string | null
}

/** State → district → mandi pickers, filled from the records actually stored. */
export function AreaPicker({ value, onChange, idPrefix, showMandi = true }: { value: AreaValue; onChange: (v: AreaValue) => void; idPrefix: string; showMandi?: boolean }) {
  const { t } = useTranslation()
  const { regions, dataVersion } = useMarket()
  const [districts, setDistricts] = useState<{ name: string; markets: number }[]>([])
  const [mandis, setMandis] = useState<Mandi[]>([])

  useEffect(() => {
    let alive = true
    if (!value.state_code) {
      setDistricts([])
      return
    }
    api
      .districts(value.state_code)
      .then((d) => alive && setDistricts(d.districts))
      .catch(() => alive && setDistricts([]))
    return () => {
      alive = false
    }
  }, [value.state_code, dataVersion])

  useEffect(() => {
    let alive = true
    if (!showMandi || !value.state_code) {
      setMandis([])
      return
    }
    api
      .mandis({ state_code: value.state_code, district: value.district, limit: 500 })
      .then((d) => alive && setMandis(d.mandis))
      .catch(() => alive && setMandis([]))
    return () => {
      alive = false
    }
  }, [showMandi, value.state_code, value.district, dataVersion])

  const states = regions.filter((r) => r.type === 'state')
  const uts = regions.filter((r) => r.type === 'ut')
  return (
    <>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${idPrefix}-state`}>{t('location.state')}</Label>
        <NativeSelect
          id={`${idPrefix}-state`}
          value={value.state_code ?? ''}
          onChange={(e) => onChange({ state_code: e.target.value || null, district: null, market_key: null })}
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
        </NativeSelect>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${idPrefix}-district`}>{t('location.district')}</Label>
        <NativeSelect
          id={`${idPrefix}-district`}
          value={value.district ?? ''}
          disabled={!value.state_code}
          onChange={(e) => onChange({ ...value, district: e.target.value || null, market_key: null })}
        >
          <option value="">{t('location.allDistricts')}</option>
          {districts.map((d) => (
            <option key={d.name} value={d.name}>
              {d.name} ({d.markets})
            </option>
          ))}
        </NativeSelect>
      </div>
      {showMandi && (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${idPrefix}-mandi`}>{t('location.mandi')}</Label>
          <NativeSelect
            id={`${idPrefix}-mandi`}
            value={value.market_key ?? ''}
            disabled={!value.state_code}
            onChange={(e) => onChange({ ...value, market_key: e.target.value || null })}
          >
            <option value="">{t('location.allMandis')}</option>
            {mandis.map((m) => (
              <option key={m.key} value={m.key}>
                {m.name}
                {value.district ? '' : ` · ${m.district}`}
              </option>
            ))}
          </NativeSelect>
        </div>
      )}
    </>
  )
}

/** "Source: …, reported …" footer line used under hub tables and charts. */
export function SourceLine({ sources, latest }: { sources: string[] | null | undefined; latest: string | null | undefined }) {
  const { t, i18n } = useTranslation()
  if (!sources?.length && !latest) return null
  return (
    <p className="text-muted-foreground mt-3 text-xs">
      {sources?.length ? `${t('common.source')}: ${sources.map((s) => t(`sources.names.${s}` as 'sources.names.ogd', { defaultValue: s })).join(', ')}` : ''}
      {latest ? ` · ${t('common.reportedOn', { date: formatDate(latest, i18n.language as Language) })}` : ''}
    </p>
  )
}
