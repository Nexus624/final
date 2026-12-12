import { Globe } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { LanguageSwitcher } from '@/components/common/LanguageSwitcher'
import { PageHeader } from '@/components/common/PageHeader'
import { Section } from '@/components/common/Section'
import { SystemStatusCard } from '@/components/common/SystemStatusCard'
import { SignalRulesForm } from '@/components/market/SignalRulesForm'
import { env } from '@/config/env'

export function SettingsPage() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <PageHeader navKey="settings" />
      <Section icon={<Globe className="size-5" />} title={t('settings.languageTitle')} subtitle={t('settings.languageDescription')}>
        <LanguageSwitcher tone="light" size="lg" />
      </Section>
      <SignalRulesForm />
      <div className="grid gap-6 lg:grid-cols-2">
        <SystemStatusCard />
        <Section title={t('settings.configTitle')} subtitle={t('settings.configDescription')}>
          <dl className="grid gap-4 text-base sm:grid-cols-2">
            <div>
              <dt className="text-muted-foreground text-sm">{t('settings.apiBaseUrl')}</dt>
              <dd className="mt-1 font-mono text-sm break-all">{env.apiBaseUrl}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground text-sm">{t('settings.unitLabel')}</dt>
              <dd className="mt-1 font-semibold">
                {t('units.quintal')} ({t('units.quintalExplained')}), {t('units.currency')}
              </dd>
            </div>
          </dl>
        </Section>
      </div>
    </div>
  )
}
