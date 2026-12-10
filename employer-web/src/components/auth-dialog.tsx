import * as Dialog from '@radix-ui/react-dialog'
import { X } from 'lucide-react'
import type { ReactNode } from 'react'
import { LanguageToggle } from '@/components/language-toggle'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/**
 * The login / register popup from the Figma file: the page stays visible behind a blurred, dimmed layer;
 * a white card warming to peach, language switch top-left, close top-right.
 * Radix handles focus trapping, Escape to close and returning focus.
 * On phones it becomes a full-height sheet so the keyboard never hides the button.
 */
export function AuthDialog({ open, onClose, title, subtitle, wide = false, children }: {
  open: boolean; onClose: () => void; title: string; subtitle: string; wide?: boolean; children: ReactNode
}) {
  const { t } = useI18n()
  return (
    <Dialog.Root open={open} onOpenChange={(o) => { if (!o) onClose() }}>
      <Dialog.Portal>
        <Dialog.Overlay className="fade-in fixed inset-0 z-40 bg-[#3d2a2a]/45 backdrop-blur-[6px]" />
        <Dialog.Content
          // The Dev Mode panel sits outside the popup; using it must not close the popup.
          onInteractOutside={(e) => { if ((e.target as Element | null)?.closest?.('[data-dev-mode]')) e.preventDefault() }}
          onOpenAutoFocus={(e) => {
            // Start in the first box on a computer. On a phone, don't pop the keyboard over the form straight away.
            e.preventDefault()
            const el = e.currentTarget as HTMLElement
            const first = el.querySelector<HTMLInputElement>('input')
            if (first && window.matchMedia('(min-width: 640px)').matches) first.focus()
            else el.focus()
          }}
          className={cn(
            'sheet sheet-in fixed z-50 overflow-y-auto outline-none shadow-[0_30px_80px_-20px_rgba(120,30,30,.45)]',
            'inset-0 px-6 pb-8 pt-4',
            'sm:inset-auto sm:left-1/2 sm:top-1/2 sm:max-h-[calc(100dvh-3rem)] sm:w-[calc(100%-3rem)] sm:-translate-x-1/2 sm:-translate-y-1/2 sm:rounded-[2.5rem] sm:px-10 sm:pb-10 sm:pt-6',
            wide ? 'sm:max-w-[46rem]' : 'sm:max-w-[34rem]',
          )}
        >
          <div className="-mx-2 mb-4 flex items-center justify-between">
            <LanguageToggle testId="lang-toggle-popup" />
            <Dialog.Close className="grid size-11 cursor-pointer place-items-center rounded-full text-accent hover:bg-accent-soft" aria-label={t('close')}>
              <X size={26} strokeWidth={2} aria-hidden />
            </Dialog.Close>
          </div>
          <Dialog.Title className="font-display text-[clamp(2.5rem,6vw,3.5rem)] font-bold leading-none text-accent">{title}</Dialog.Title>
          <Dialog.Description className="mb-8 mt-3 text-base text-accent sm:text-lg">{subtitle}</Dialog.Description>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
