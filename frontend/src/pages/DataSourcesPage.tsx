import { useEffect, useRef, useState, type FormEvent } from 'react'
import { AlertTriangle, CheckCircle2, FlaskConical, History, KeyRound, ListChecks, RefreshCw, Trash2, Upload } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { ApiErrorView } from '@/components/common/ApiErrorView'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryView } from '@/components/common/QueryView'
import { Section } from '@/components/common/Section'
import { CropSelect, DataKindBadge, FreshnessBadge } from '@/components/market/HubBits'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect } from '@/components/ui/native-select'
import { num, Table, Td, Th } from '@/components/ui/table'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api, describeError, type ApiErrorInfo } from '@/lib/api'
import { formatDate, formatDateTime, formatNumber } from '@/lib/format'
import { cn } from '@/lib/utils'
import type { Language } from '@/i18n'
import type { SourceStatus, SyncRun } from '@/types/market'

const RUN_STYLES: Record<SyncRun['status'], string> = {
  success: 'bg-emerald-100 text-emerald-900',
  partial: 'bg-amber-100 text-amber-900',
  failed: 'bg-red-100 text-red-800',
  running: 'bg-sky-100 text-sky-900',
  skipped: 'bg-slate-100 text-slate-700',
}

function RunBadge({ status }: { status: SyncRun['status'] }) {
  const { t } = useTranslation()
  return <span className={cn('rounded-full px-2 py-0.5 text-xs font-semibold', RUN_STYLES[status])}>{t(`sources.run.${status}`)}</span>
}

function SourceCard({ s, onSynced }: { s: SourceStatus; onSynced: () => void }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiErrorInfo | null>(null)
  const [done, setDone] = useState<SyncRun | null>(null)
  const running = s.last_run?.status === 'running'

  async function sync(force = false) {
    setBusy(true)
    setError(null)
    setDone(null)
    try {
      setDone(await api.syncNow({ source: s.id, force }))
      onSynced()
    } catch (e) {
      setError(describeError(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="flex flex-col gap-2 rounded-xl border bg-white/85 p-4 text-slate-900">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold">{t(`sources.names.${s.id}` as 'sources.names.ogd_current', { defaultValue: s.name })}</h3>
          <p className="text-muted-foreground text-xs">{s.publisher}</p>
        </div>
        {s.access === 'not_integrated' ? (
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">{t('sources.notIntegrated')}</span>
        ) : s.configured ? (
          <span className="flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-900">
            <CheckCircle2 className="size-3" aria-hidden /> {t('sources.configured')}
          </span>
        ) : (
          <span className="flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900">
            <KeyRound className="size-3" aria-hidden /> {t(s.access === 'api_key' ? 'sources.needsKey' : 'sources.manual')}
          </span>
        )}
      </div>
      <p className="text-sm">{t(`sources.about.${s.id}` as 'sources.about.ogd_current', { defaultValue: '' })}</p>
      <p className="text-muted-foreground text-xs">
        {t('sources.arrivals')}: {s.provides_arrivals ? t('common.yes') : t('common.no')}
      </p>
      {s.access !== 'not_integrated' && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <FreshnessBadge f={s.freshness} />
          {s.last_success && (
            <span className="text-muted-foreground text-xs">
              {t('sources.lastSuccess', { when: formatDateTime(s.last_success.finished_at ?? s.last_success.started_at, lang) })}
            </span>
          )}
          {!s.last_success && !running && <span className="text-muted-foreground text-xs">{t('sources.neverSynced')}</span>}
        </div>
      )}
      {running && !busy && (
        <p className="flex items-start gap-1.5 rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-900">
          <RefreshCw className="mt-0.5 size-3.5 shrink-0 animate-spin" aria-hidden />
          {t('sources.runningNow', { count: formatNumber(s.last_run?.fetched ?? 0) })}
        </p>
      )}
      {s.stale_warning && (
        <p className="flex items-start gap-1.5 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          {t('sources.staleWarning', { date: s.latest_reported_date ? formatDate(s.latest_reported_date, lang) : '—' })}
        </p>
      )}
      {s.last_run?.status === 'failed' && s.last_run.error && (
        <p className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-800">
          {t('sources.lastError')}: {s.last_run.error}
        </p>
      )}
      {s.access === 'api_key' && (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => sync(false)} disabled={busy || running || !s.configured}>
            <RefreshCw className={cn(busy && 'animate-spin')} /> {busy ? t('sources.syncing') : t('sources.syncNow')}
          </Button>
          {s.configured && (
            <Button size="sm" variant="outline" onClick={() => sync(true)} disabled={busy || running}>
              {t('sources.forceSync')}
            </Button>
          )}
        </div>
      )}
      {done && (
        <p className="text-xs text-emerald-800">
          {t('sources.syncResult', { fetched: done.fetched, inserted: done.inserted, updated: done.updated, duplicates: done.duplicates, rejected: done.rejected })}
        </p>
      )}
      {error &&
        (error.code === 'sync_too_soon' ? (
          // Not a failure: the stored data is current. Shown as a note, not as an error.
          <p className="rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-900">{t('errors.codes.sync_too_soon')}</p>
        ) : (
          <ApiErrorView error={error} />
        ))}
      <a href={s.url} target="_blank" rel="noreferrer noopener" className="text-primary text-xs underline">
        {s.url}
      </a>
    </article>
  )
}

/** Past prices for one crop in one state from the official variety-wise dataset (needs the data.gov.in key). */
function HistoryLoader({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation()
  const { regions, location } = useMarket()
  const [crop, setCrop] = useState<string | null>(null)
  const [state, setState] = useState<string>(location.state_code ?? '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiErrorInfo | null>(null)
  const [done, setDone] = useState<SyncRun | null>(null)

  async function load() {
    if (!crop || !state) return
    setBusy(true)
    setError(null)
    setDone(null)
    try {
      setDone(await api.syncNow({ source: 'ogd_variety', crop_id: crop, state_code: state }))
      onDone()
    } catch (e) {
      setError(describeError(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="hl-crop">{t('filters.crop')}</Label>
          <CropSelect id="hl-crop" value={crop} onChange={setCrop} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="hl-state">{t('location.state')}</Label>
          <NativeSelect id="hl-state" value={state} onChange={(e) => setState(e.target.value)}>
            <option value="" disabled>
              {t('sources.history.chooseState')}
            </option>
            {regions.map((r) => (
              <option key={r.code} value={r.code}>
                {r.name}
              </option>
            ))}
          </NativeSelect>
        </div>
      </div>
      <Button className="self-start" onClick={load} disabled={busy || !crop || !state}>
        <History className={cn(busy && 'animate-pulse')} /> {busy ? t('sources.history.loading') : t('sources.history.load')}
      </Button>
      {busy && <p className="text-muted-foreground text-xs">{t('sources.history.wait')}</p>}
      {done && (
        <p className="text-xs text-emerald-800">
          {t('sources.syncResult', { fetched: done.fetched, inserted: done.inserted, updated: done.updated, duplicates: done.duplicates, rejected: done.rejected })}
        </p>
      )}
      {done && done.fetched === 0 && <p className="text-xs text-amber-800">{t('sources.history.none')}</p>}
      {error && <ApiErrorView error={error} />}
    </div>
  )
}

function ImportForm({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation()
  const fileRef = useRef<HTMLInputElement>(null)
  const [kind, setKind] = useState<'observed' | 'synthetic'>('observed')
  const [unit, setUnit] = useState<'quintal' | 'kg'>('quintal')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiErrorInfo | null>(null)
  const [msg, setMsg] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    const file = fileRef.current?.files?.[0]
    if (!file) return
    setBusy(true)
    setError(null)
    setMsg(null)
    try {
      const r = await api.importRecords(file, { data_kind: kind, source_note: note.trim(), price_unit: unit })
      setMsg(
        t('sources.import.result', { inserted: r.inserted, updated: r.updated, duplicates: r.duplicates, rejected: r.rejected, arrivals: r.arrivals_included }) +
          (r.unmatched_commodities.length ? ` ${t('sources.import.unmatched', { list: r.unmatched_commodities.slice(0, 8).join(', ') })}` : ''),
      )
      onDone()
    } catch (err) {
      setError(describeError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
      <div className="flex flex-col gap-1.5 sm:col-span-2">
        <Label htmlFor="imp-file">{t('sources.import.file')}</Label>
        <Input id="imp-file" ref={fileRef} type="file" accept=".csv,text/csv" required />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="imp-kind">{t('sources.import.kind')}</Label>
        <NativeSelect id="imp-kind" value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>
          <option value="observed">{t('sources.import.kindObserved')}</option>
          <option value="synthetic">{t('sources.import.kindSynthetic')}</option>
        </NativeSelect>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="imp-unit">{t('sources.import.unit')}</Label>
        <NativeSelect id="imp-unit" value={unit} onChange={(e) => setUnit(e.target.value as typeof unit)}>
          <option value="quintal">{t('units.perQuintal')}</option>
          <option value="kg">{t('sources.import.perKg')}</option>
        </NativeSelect>
      </div>
      <div className="flex flex-col gap-1.5 sm:col-span-2">
        <Label htmlFor="imp-note">{t('sources.import.note')}</Label>
        <Input id="imp-note" value={note} minLength={3} maxLength={300} required placeholder={t('sources.import.notePlaceholder')} onChange={(e) => setNote(e.target.value)} />
      </div>
      <p className="text-muted-foreground text-xs sm:col-span-2">{t('sources.import.columns')}</p>
      <div className="sm:col-span-2">
        <Button type="submit" size="lg" disabled={busy}>
          <Upload /> {busy ? t('common.loading') : t('sources.import.submit')}
        </Button>
      </div>
      {msg && <p className="text-sm text-emerald-800 sm:col-span-2">{msg}</p>}
      {error && (
        <div className="sm:col-span-2">
          <ApiErrorView error={error} />
        </div>
      )}
    </form>
  )
}

function DemoData({ kinds, onChange }: { kinds: string[]; onChange: () => void }) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiErrorInfo | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const has = kinds.includes('synthetic')

  async function run(fn: () => Promise<string>) {
    setBusy(true)
    setError(null)
    try {
      setMsg(await fn())
      onChange()
    } catch (e) {
      setError(describeError(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm">{t('sources.demo.description')}</p>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" disabled={busy} onClick={() => run(async () => t('sources.demo.loaded', { count: (await api.loadSyntheticRecords()).inserted }))}>
          <FlaskConical /> {t('sources.demo.load')}
        </Button>
        {has && (
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => {
              if (window.confirm(t('sources.demo.confirmDelete'))) run(async () => t('sources.demo.deleted', { count: (await api.deleteRecords('synthetic')).deleted }))
            }}
          >
            <Trash2 /> {t('sources.demo.delete')}
          </Button>
        )}
      </div>
      {msg && <p className="text-sm text-emerald-800">{msg}</p>}
      {error && <ApiErrorView error={error} />}
    </div>
  )
}

export function DataSourcesPage() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language as Language
  const { dataVersion, bumpData } = useMarket()
  const sources = useApiQuery(() => api.sources(), [dataVersion])
  const runs = useApiQuery(() => api.syncRuns(), [dataVersion])
  // While a refresh runs in the background (scheduled or from another tab), re-read the status
  // every few seconds so the record count and "last refresh" move without reloading the page.
  const anyRunning = sources.data?.sources.some((s) => s.last_run?.status === 'running') ?? false
  useEffect(() => {
    if (!anyRunning) return
    const id = window.setInterval(bumpData, 5000)
    return () => window.clearInterval(id)
  }, [anyRunning, bumpData])

  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="dataSources" />
      <QueryView q={sources}>
        {(d) => (
          <>
            <div className="glass flex flex-wrap items-center gap-3 rounded-2xl p-3 text-sm">
              <span>
                {t('sources.recordsTotal')}: <strong className="tabular-nums">{formatNumber(d.records_total)}</strong>
              </span>
              <DataKindBadge kinds={d.data_kinds} />
              <span className="text-muted-foreground text-xs">
                {d.scheduler.running ? t('sources.schedulerOn', { minutes: d.scheduler.interval_minutes }) : t('sources.schedulerOff')}
              </span>
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              {d.sources.map((s) => (
                <SourceCard key={s.id} s={s} onSynced={bumpData} />
              ))}
            </div>
            {!d.sources.some((s) => s.access === 'api_key' && s.configured) && (
              <Section icon={<KeyRound className="size-5" />} title={t('sources.key.title')}>
                <ol className="flex list-decimal flex-col gap-1 pl-5 text-sm">
                  <li>{t('sources.key.step1')}</li>
                  <li>{t('sources.key.step2')}</li>
                  <li>
                    {t('sources.key.step3')} <code className="rounded bg-slate-100 px-1">DATA_GOV_IN_API_KEY=…</code>
                  </li>
                  <li>{t('sources.key.step4')}</li>
                </ol>
                <p className="text-muted-foreground mt-2 text-xs">{t('sources.key.note')}</p>
              </Section>
            )}
            {d.sources.some((s) => s.id === 'ogd_variety' && s.configured) && (
              <Section icon={<History className="size-5" />} title={t('sources.history.title')} subtitle={t('sources.history.subtitle')}>
                <HistoryLoader onDone={bumpData} />
              </Section>
            )}
            <div className="grid gap-6 lg:grid-cols-2">
              <Section icon={<Upload className="size-5" />} title={t('sources.import.title')} subtitle={t('sources.import.subtitle')}>
                <ImportForm onDone={bumpData} />
              </Section>
              <Section icon={<FlaskConical className="size-5" />} title={t('sources.demo.title')} subtitle={t('sources.demo.subtitle')}>
                <DemoData kinds={d.data_kinds} onChange={bumpData} />
              </Section>
            </div>
          </>
        )}
      </QueryView>
      <Section icon={<ListChecks className="size-5" />} title={t('sources.log.title')} subtitle={t('sources.log.subtitle')}>
        <QueryView q={runs}>
          {(d) =>
            d.runs.length === 0 ? (
              <p className="text-muted-foreground text-sm">{t('sources.log.empty')}</p>
            ) : (
              <div className="max-h-96 overflow-auto">
                <Table>
                  <thead className="sticky top-0 bg-white">
                    <tr>
                      <Th>{t('sources.log.started')}</Th>
                      <Th>{t('sources.log.source')}</Th>
                      <Th>{t('sources.log.status')}</Th>
                      <Th className={num}>{t('sources.log.fetched')}</Th>
                      <Th className={num}>{t('sources.log.inserted')}</Th>
                      <Th className={num}>{t('sources.log.updated')}</Th>
                      <Th className={num}>{t('sources.log.duplicates')}</Th>
                      <Th className={num}>{t('sources.log.rejected')}</Th>
                      <Th>{t('sources.log.error')}</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.runs.map((r) => (
                      <tr key={r.id}>
                        <Td className="whitespace-nowrap">{formatDateTime(r.started_at, lang)}</Td>
                        <Td>
                          {t(`sources.names.${r.source}` as 'sources.names.ogd_current', { defaultValue: r.source })}
                          <div className="text-muted-foreground text-xs">{t(`sources.trigger.${r.trigger}` as 'sources.trigger.manual', { defaultValue: r.trigger })}</div>
                        </Td>
                        <Td>
                          <RunBadge status={r.status} />
                        </Td>
                        <Td className={num}>{formatNumber(r.fetched)}</Td>
                        <Td className={num}>{formatNumber(r.inserted)}</Td>
                        <Td className={num}>{formatNumber(r.updated)}</Td>
                        <Td className={num}>{formatNumber(r.duplicates)}</Td>
                        <Td className={num}>{formatNumber(r.rejected)}</Td>
                        <Td className="max-w-64 text-xs break-words text-red-800">{r.error ?? ''}</Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
              </div>
            )
          }
        </QueryView>
      </Section>
    </div>
  )
}
