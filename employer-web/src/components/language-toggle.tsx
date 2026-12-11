import * as Menu from '@radix-ui/react-dropdown-menu'
import { Check, ChevronDown, Languages } from 'lucide-react'
import { LANGUAGES, useI18n, type Lang } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/**
 * The language button and its list. Each language is written in its own script,
 * so someone who reads only Tamil can still find "தமிழ்". The translate icon is the
 * same in every language, so the button itself can be found from any page.
 * `compact` keeps only the icon on narrow screens (the button still has a name).
 */
export function LanguageToggle({ compact = false, className, testId = 'lang-toggle' }: { compact?: boolean; className?: string; testId?: string }) {
  const { lang, setLang, t } = useI18n()
  return (
    <Menu.Root modal={false}>
      <Menu.Trigger data-testid={testId} aria-label={compact ? t('chooseLanguage') : undefined}
        className={cn('group inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center gap-2 rounded-full px-3 text-sm font-medium text-accent outline-none hover:bg-accent-soft focus-visible:ring-2 focus-visible:ring-accent data-[state=open]:bg-accent-soft', className)}>
        <Languages size={18} aria-hidden />
        <span className={compact ? 'hidden sm:inline' : ''}>{t('language')}</span>
        <ChevronDown size={15} aria-hidden className={cn('transition-transform duration-200 group-data-[state=open]:rotate-180 motion-reduce:transition-none', compact && 'hidden sm:block')} />
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content align="end" sideOffset={8} collisionPadding={12} aria-label={t('chooseLanguage')}
          className="z-[60] max-h-[min(32rem,var(--radix-dropdown-menu-content-available-height))] min-w-[15.5rem] overflow-y-auto rounded-[1.25rem] border border-accent/15 bg-[#fffaf7] p-1.5 shadow-[0_20px_50px_rgba(120,40,30,.18)] [animation:fade-in_140ms_ease-out]">
          <Menu.RadioGroup value={lang} onValueChange={(v) => setLang(v as Lang)}>
            {LANGUAGES.map((l) => (
              <Menu.RadioItem key={l.code} value={l.code} data-testid={`lang-${l.code}`}
                className="flex min-h-11 cursor-pointer items-center gap-3 rounded-xl px-3 text-accent outline-none select-none data-[highlighted]:bg-accent-soft data-[state=checked]:font-semibold">
                <span lang={l.code} className="text-[0.975rem]">{l.name}</span>
                {l.code !== 'en' && <span className="text-xs font-normal text-muted">{l.english}</span>}
                <Menu.ItemIndicator className="ml-auto"><Check size={16} aria-hidden /></Menu.ItemIndicator>
              </Menu.RadioItem>
            ))}
          </Menu.RadioGroup>
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  )
}
