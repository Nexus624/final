import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import type { ApiQueryState } from '@/hooks/useApiQuery'
import { ApiErrorView } from './ApiErrorView'
import { LoadingState } from './StateViews'

/** Loading → error → content, for one query. */
export function QueryView<T>({ q, children, slow }: { q: ApiQueryState<T>; children: (data: T) => ReactNode; slow?: boolean }) {
  const { t } = useTranslation()
  if (q.loading && !q.data) return <LoadingState title={slow ? t('common.calculating') : undefined} />
  if (q.error) return <ApiErrorView error={q.error} onRetry={q.refetch} />
  if (!q.data) return null
  return <>{children(q.data)}</>
}
