import * as React from 'react'
import { cn } from '@/lib/utils'

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn('block w-full min-h-28 rounded-lg border border-accent/60 bg-transparent px-3.5 py-3 text-base text-foreground placeholder:text-muted/70 hover:border-accent aria-[invalid=true]:border-2 aria-[invalid=true]:border-danger aria-[invalid=true]:bg-danger-soft', className)}
      {...props}
    />
  ),
)
Textarea.displayName = 'Textarea'
