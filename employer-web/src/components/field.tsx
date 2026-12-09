import type { ReactNode } from 'react'
import { Label } from '@/components/ui/label'

/** Labelled form field with hint and error wired for screen readers. */
export function Field({ id, label, hint, error, optional, children }: {
  id: string; label: string; hint?: string; error?: string; optional?: boolean; children: ReactNode
}) {
  return (
    <div>
      <Label htmlFor={id}>
        {label} {optional && <span className="font-normal text-muted">(optional)</span>}
      </Label>
      {children}
      {hint && !error && <p id={`${id}-hint`} className="mt-1 text-sm text-muted">{hint}</p>}
      {error && <p id={`${id}-err`} role="alert" className="mt-1 text-sm text-danger">{error}</p>}
    </div>
  )
}
