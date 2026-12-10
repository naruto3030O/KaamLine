import { Languages } from 'lucide-react'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/**
 * Shows the *other* language's name, in that language ("हिन्दी" on the English page),
 * so someone who reads only that language can still find the switch.
 * `compact` hides the word on narrow screens and keeps the icon (with an accessible name).
 */
export function LanguageToggle({ compact = false, className, testId = 'lang-toggle' }: { compact?: boolean; className?: string; testId?: string }) {
  const { lang, setLang, t } = useI18n()
  return (
    <button type="button" onClick={() => setLang(lang === 'en' ? 'hi' : 'en')} aria-label={t('langSwitchLabel')}
      lang={lang === 'en' ? 'hi' : 'en'} data-testid={testId}
      className={cn('inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center gap-2 rounded-full px-3 text-sm font-medium text-accent hover:bg-accent-soft', className)}>
      <Languages size={18} aria-hidden />
      <span className={compact ? 'hidden sm:inline' : ''}>{t('langSwitch')}</span>
    </button>
  )
}
