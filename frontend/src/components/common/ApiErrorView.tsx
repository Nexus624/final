import { useTranslation } from 'react-i18next'
import type { ApiErrorInfo } from '@/lib/api'
import { ErrorState } from './StateViews'

/** Translates an API error (key + params) in the current language. */
// eslint-disable-next-line react-refresh/only-export-components
export function useErrorText() {
  const { t } = useTranslation()
  return (e: ApiErrorInfo) => (t as unknown as (k: string, p?: object) => string)(e.key, e.params ?? {})
}

export function ApiErrorView({ error, onRetry, className }: { error: ApiErrorInfo; onRetry?: () => void; className?: string }) {
  const { t } = useTranslation()
  const text = useErrorText()
  return <ErrorState className={className} title={t('errors.unknown')} description={text(error)} onRetry={onRetry} />
}
