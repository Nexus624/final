import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { EmptyState } from '@/components/common/StateViews'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'

export function NotFoundPage() {
  const { t } = useTranslation()
  return (
    <Card>
      <CardContent>
        <EmptyState farmer title={t('notFound.title')} description={t('notFound.description')}>
          <Button asChild size="lg">
            <Link to="/">{t('notFound.back')}</Link>
          </Button>
        </EmptyState>
      </CardContent>
    </Card>
  )
}
