import { RotateCw, Server } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ErrorState, LoadingState } from '@/components/common/StateViews'
import { useErrorText } from '@/components/common/ApiErrorView'
import { useHealthContext } from '@/components/layout/HealthContext'
import type { Language } from '@/i18n'
import { formatDateTime } from '@/lib/format'
import type { ComponentStatus } from '@/types/api'

const STATUS_VARIANT: Record<ComponentStatus, 'success' | 'warning' | 'destructive' | 'secondary'> = {
  ok: 'success',
  degraded: 'warning',
  not_configured: 'secondary',
  error: 'destructive',
}

const KNOWN_DEPS = ['analytics_stack', 'database'] as const
type KnownDep = (typeof KNOWN_DEPS)[number]
const isKnownDep = (n: string): n is KnownDep => (KNOWN_DEPS as readonly string[]).includes(n)

const fmtUptime = (s: number) => {
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  return h ? `${h}h ${m}m` : m ? `${m}m ${Math.floor(s % 60)}s` : `${Math.floor(s)}s`
}

/** Live backend status from GET /api/v1/health. */
export function SystemStatusCard() {
  const { t, i18n } = useTranslation()
  const { data, error, loading, refetch } = useHealthContext()
  const errorText = useErrorText()
  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-2">
        <div>
          <CardTitle className="flex items-center gap-2">
            <Server className="text-primary size-5" aria-hidden /> {t('health.title')}
          </CardTitle>
          <CardDescription className="mt-1.5">{t('health.description')}</CardDescription>
        </div>
        <Button variant="outline" onClick={refetch} disabled={loading}>
          <RotateCw className={loading ? 'animate-spin' : ''} /> {t('health.refresh')}
        </Button>
      </CardHeader>
      <CardContent>
        {loading && !data ? (
          <LoadingState title={t('health.contacting')} className="py-6" />
        ) : error ? (
          <ErrorState title={t('health.unreachable')} description={errorText(error)} onRetry={refetch} className="py-6" />
        ) : data ? (
          <div className="flex flex-col gap-4">
            <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <div>
                <dt className="text-muted-foreground text-xs">{t('health.status')}</dt>
                <dd className="mt-1">
                  <Badge variant={STATUS_VARIANT[data.status]}>{t(`health.values.${data.status}`)}</Badge>
                </dd>
              </div>
              <div>
                <dt className="text-muted-foreground text-xs">{t('health.version')}</dt>
                <dd className="mt-1 font-medium">{data.version}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground text-xs">{t('health.environment')}</dt>
                <dd className="mt-1 font-medium">{data.environment}</dd>
              </div>
              <div>
                <dt className="text-muted-foreground text-xs">{t('health.uptime')}</dt>
                <dd className="mt-1 font-medium tabular-nums">{fmtUptime(data.uptime_seconds)}</dd>
              </div>
            </dl>
            <ul className="divide-y rounded-xl border bg-white/60 text-slate-900">
              {data.dependencies.map((d) => (
                <li key={d.name} className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
                  <div className="min-w-0">
                    <div className="font-semibold">{isKnownDep(d.name) ? t(`health.deps.${d.name}`) : d.name}</div>
                    {isKnownDep(d.name) && <div className="text-muted-foreground">{t(`health.depDescriptions.${d.name}`)}</div>}
                    <div className="text-muted-foreground/80 mt-0.5 font-mono text-[11px] break-words" title={t('health.technicalDetail')}>
                      {d.detail}
                    </div>
                  </div>
                  <Badge variant={STATUS_VARIANT[d.status]}>{t(`health.values.${d.status}`)}</Badge>
                </li>
              ))}
            </ul>
            <p className="text-muted-foreground text-xs">
              {t('health.checkedAt', { time: formatDateTime(data.timestamp, i18n.language as Language) })}
            </p>
          </div>
        ) : null}
      </CardContent>
    </Card>
  )
}
