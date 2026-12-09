import { Languages } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/lib/i18n'

/** Shows the *other* language's name, in that language, so a reader of either can find it. */
export function LanguageToggle() {
  const { lang, setLang, t } = useI18n()
  return (
    <Button variant="ghost" className="px-3" onClick={() => setLang(lang === 'en' ? 'hi' : 'en')} aria-label={t('langSwitchLabel')}
      lang={lang === 'en' ? 'hi' : 'en'} data-testid="lang-toggle">
      <Languages size={16} aria-hidden /> {t('langSwitch')}
    </Button>
  )
}
