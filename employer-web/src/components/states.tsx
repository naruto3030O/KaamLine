import type { ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/lib/i18n'

/** Nothing here yet: says what to do next. */
export function EmptyState({ title, body, children }: { title: string; body: string; children?: ReactNode }) {
  return (
    <div className="rounded-card border border-dashed border-accent/40 px-6 py-12 text-center">
      <h2 className="font-display text-2xl font-bold text-accent">{title}</h2>
      <p className="mx-auto mt-2 max-w-md text-muted">{body}</p>
      {children && <div className="mt-5">{children}</div>}
    </div>
  )
}

/** Could not load: what happened, and a way to try again. */
export function ErrorState({ text, onRetry }: { text: string; onRetry: () => void }) {
  const { t } = useI18n()
  return (
    <div className="rounded-card border border-danger/40 px-6 py-5">
      <p role="alert" className="font-medium text-danger">{text}</p>
      <Button variant="outline" className="mt-3" onClick={onRetry}>{t('tryAgain')}</Button>
    </div>
  )
}
