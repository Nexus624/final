import { Bell } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Popover } from '@/components/ui/popover'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api } from '@/lib/api'
import { farmerParams, SEVERITY_STYLES } from '@/lib/signals'
import { cn } from '@/lib/utils'

/** Supply-demand alerts for the chosen location (real signals, never placeholder counts). */
export function NotificationBell() {
  const { t } = useTranslation()
  const { location, cropName, dataVersion } = useMarket()
  const q = useApiQuery(() => api.marketSignals({ state_code: location.state_code, district: location.district }), [
    location.state_code,
    location.district,
    dataVersion,
  ])
  const alerts = (q.data?.alerts ?? []).filter((a) => a.severity !== 'low')
  const high = alerts.filter((a) => a.severity === 'high').length
  return (
    <Popover
      label={t('header.notifications')}
      trigger={
        <span className="relative">
          <Bell className="size-5" aria-hidden />
          {high > 0 && (
            <span className="absolute -top-1.5 -right-2 min-w-4 rounded-full bg-red-500 px-1 text-center text-[10px] leading-4 font-bold text-white">
              {high > 9 ? '9+' : high}
            </span>
          )}
        </span>
      }
    >
      {(close) => (
        <div>
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-semibold">{t('header.notifications')}</h2>
            <Link to="/market-signals" onClick={close} className="text-primary text-xs font-semibold hover:underline">
              {t('common.viewAll')}
            </Link>
          </div>
          {q.loading && <p className="text-muted-foreground py-4 text-sm">{t('common.loading')}</p>}
          {!q.loading && alerts.length === 0 && <p className="text-muted-foreground py-4 text-sm">{t('header.noNotifications')}</p>}
          <ul className="flex max-h-80 flex-col gap-2 overflow-y-auto">
            {alerts.slice(0, 6).map((a) => (
              <li key={a.id} className="rounded-xl border p-2.5 text-sm">
                <div className="flex items-start gap-2">
                  <span className={cn('rounded-md border px-1.5 text-[11px] font-semibold', SEVERITY_STYLES[a.severity])}>
                    {t(`severity.${a.severity}`)}
                  </span>
                  <span className="flex-1">{t(`signals.farmer.${a.type}`, farmerParams(a, cropName))}</span>
                </div>
                <div className="text-muted-foreground mt-1 text-xs">
                  {a.market}, {a.district} · {t('common.reportedOn', { date: a.freshness.reported_date })}
                  {a.data_kinds.includes('synthetic') && <> · {t('dataKind.synthetic')}</>}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Popover>
  )
}
