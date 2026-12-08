import * as React from 'react'
import { cn } from '@/lib/utils'

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn('block w-full min-h-28 rounded-lg border border-border bg-surface px-3 py-2 text-base text-foreground placeholder:text-muted/70 aria-[invalid=true]:border-danger', className)}
      {...props}
    />
  ),
)
Textarea.displayName = 'Textarea'
