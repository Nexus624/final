import { useEffect, useState, type FormEvent } from 'react'
import { CheckCircle2, RotateCcw, Save, Siren } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { ApiErrorView } from '@/components/common/ApiErrorView'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api, describeError, type ApiErrorInfo } from '@/lib/api'
import type { SignalRules } from '@/types/market'

const KEYS: (keyof SignalRules)[] = [
  'recent_days',
  'baseline_days',
  'min_baseline_points',
  'max_data_age_days',
  'excess_arrival_ratio',
  'high_excess_arrival_ratio',
  'shortage_arrival_ratio',
  'severe_shortage_arrival_ratio',
  'price_move_pct',
  'zscore_threshold',
  'volatility_cv_pct',
  'perishable_shelf_days',
]

function RulesForm({ initial }: { initial: SignalRules }) {
  const { t } = useTranslation()
  const { bumpData } = useMarket()
  const [text, setText] = useState<Record<string, string>>(() => Object.fromEntries(KEYS.map((k) => [k, String(initial[k])])))
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState<ApiErrorInfo | null>(null)
  useEffect(() => setText(Object.fromEntries(KEYS.map((k) => [k, String(initial[k])]))), [initial])

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setSaved(false)
    try {
      const body = Object.fromEntries(KEYS.map((k) => [k, Number(text[k])])) as unknown as SignalRules
      const r = await api.saveSignalRules(body)
      setText(Object.fromEntries(KEYS.map((k) => [k, String(r[k])])))
      setSaved(true)
      bumpData()
    } catch (err) {
      setError(describeError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {KEYS.map((k) => (
          <label key={k} htmlFor={`mr-${k}`} className="flex flex-col gap-1.5 text-sm font-semibold">
            {t(`settings.marketRules.${k}`)}
            <Input
              id={`mr-${k}`}
              type="number"
              inputMode="decimal"
              step="any"
              value={text[k]}
              onChange={(e) => (setSaved(false), setText((s) => ({ ...s, [k]: e.target.value })))}
            />
          </label>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" size="lg" disabled={busy}>
          <Save /> {t('settings.marketRules.save')}
        </Button>
        <Button type="button" variant="outline" size="lg" disabled={busy} onClick={() => setText(Object.fromEntries(KEYS.map((k) => [k, String(initial[k])])))}>
          <RotateCcw /> {t('settings.marketRules.reset')}
        </Button>
        {saved && (
          <span role="status" className="flex items-center gap-2 font-semibold text-emerald-800">
            <CheckCircle2 className="size-5" aria-hidden /> {t('settings.marketRules.saved')}
          </span>
        )}
      </div>
      {error && <ApiErrorView error={error} />}
    </form>
  )
}

/** Editable thresholds for the pan-India supply and price alerts (validated by the server). */
export function SignalRulesForm() {
  const { t } = useTranslation()
  const q = useApiQuery(api.signalRules, [])
  return (
    <Section icon={<Siren className="size-5" />} title={t('settings.marketRules.title')} subtitle={t('settings.marketRules.description')}>
      <QueryView q={q}>{(r) => <RulesForm initial={r} />}</QueryView>
    </Section>
  )
}
