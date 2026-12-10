import type { ReactNode } from 'react'
import { CircleAlert } from 'lucide-react'
import { Label } from '@/components/ui/label'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/** Labelled form field with hint and error wired for screen readers. */
export function Field({ id, label, hint, error, optional, className, labelClassName, children }: {
  id: string; label: string; hint?: string; error?: string; optional?: boolean
  className?: string; labelClassName?: string; children: ReactNode
}) {
  const { t } = useI18n()
  return (
    <div className={className}>
      <Label htmlFor={id} className={labelClassName}>
        {label} {optional && <span className="font-normal text-muted">{t('optional')}</span>}
      </Label>
      {children}
      {hint && !error && <p id={`${id}-hint`} className="mt-1 text-sm text-muted">{hint}</p>}
      {error && (
        <p id={`${id}-err`} role="alert" className={cn('mt-1.5 flex items-start gap-1.5 text-sm font-medium text-danger')}>
          <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden /> {error}
        </p>
      )}
    </div>
  )
}
