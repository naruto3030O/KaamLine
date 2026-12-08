import * as React from 'react'
import { cn } from '@/lib/utils'

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, ...props }, ref) => (
    <select
      ref={ref}
      className={cn('block w-full min-h-11 rounded-lg border border-border bg-surface px-3 text-base text-foreground aria-[invalid=true]:border-danger', className)}
      {...props}
    />
  ),
)
Select.displayName = 'Select'
