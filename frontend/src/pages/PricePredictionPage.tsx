import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { PageHeader } from '@/components/common/PageHeader'
import { DetailsToggle } from '@/components/common/DetailsToggle'
import { QueryView } from '@/components/common/QueryView'
import { EmptyState } from '@/components/common/StateViews'
import { CropAreaFilters, uniqueMandis, useCropArea } from '@/components/market/CropArea'
import { ForecastPanel, HistoryPanel } from '@/components/market/MarketPanels'
import { Button } from '@/components/ui/button'
import { useDetails } from '@/context/DetailsContext'
import { useMarket } from '@/context/MarketContext'

/** Expected prices for the next days in any mandi that reports the crop, with held-out accuracy. */
export function PricePredictionPage() {
  const { t } = useTranslation()
  const { cropName } = useMarket()
  const { showDetails } = useDetails()
  const ca = useCropArea()
  const { cropId, prices } = ca

  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="pricePrediction" actions={<DetailsToggle />} />
      <CropAreaFilters idPrefix="pp" {...ca} />
      {!cropId ? (
        <EmptyState title={t('bestMarket.chooseCrop')} description={t('prediction.chooseCropHint')} />
      ) : (
        <QueryView q={prices}>
          {(d) => {
            const mandis = uniqueMandis(d.rows).slice(0, 40)
            if (!mandis.length)
              return (
                <EmptyState title={t('bestMarket.noPrices', { crop: cropName(cropId) })} description={t('bestMarket.noPricesHint')}>
                  <Button asChild variant="outline">
                    <Link to="/data-sources">{t('nav.items.dataSources.label')}</Link>
                  </Button>
                </EmptyState>
              )
            return (
              <>
                <ForecastPanel key={cropId} cropId={cropId} rows={mandis} showAccuracy={showDetails} />
                <HistoryPanel
                  cropId={cropId}
                  keys={mandis.slice(0, 3).map((m) => m.market_key)}
                  names={Object.fromEntries(mandis.map((m) => [m.market_key, m.market]))}
                />
              </>
            )
          }}
        </QueryView>
      )}
    </div>
  )
}
