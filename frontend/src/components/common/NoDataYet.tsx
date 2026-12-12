import { Link } from 'react-router-dom'
import { Database } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { QueryView } from '@/components/common/QueryView'
import { EmptyState } from '@/components/common/StateViews'
import { Button } from '@/components/ui/button'
import { findNavItem } from '@/config/navigation'
import { useMarket } from '@/context/MarketContext'
import { useApiQuery } from '@/hooks/useApiQuery'
import { api } from '@/lib/api'

/** No market records stored at all: explain the three honest ways to get data in. */
export function NoDataYet() {
  const { t } = useTranslation()
  return (
    <EmptyState farmer title={t('dashboard.empty.title')} description={t('dashboard.empty.description')}>
      <div className="flex flex-col gap-2 text-left text-sm">
        <p>• {t('dashboard.empty.optionApi')}</p>
        <p>• {t('dashboard.empty.optionCsv')}</p>
        <p>• {t('dashboard.empty.optionDemo')}</p>
        <Button asChild size="lg" className="mt-2 self-center">
          <Link to={findNavItem('dataSources').path}>
            <Database /> {t('dashboard.empty.cta')}
          </Link>
        </Button>
      </div>
    </EmptyState>
  )
}

/**
 * A filtered list came back empty. If the database holds no records at all, say so and point
 * to Data Sources; otherwise the filters are the reason, so show the given message.
 */
export function EmptyOrNoData({ title, description }: { title: string; description: string }) {
  const { dataVersion } = useMarket()
  const overview = useApiQuery(() => api.overview({}), [dataVersion])
  return (
    <QueryView q={overview}>
      {(o) => (o.has_data ? <EmptyState title={title} description={description} /> : <NoDataYet />)}
    </QueryView>
  )
}
