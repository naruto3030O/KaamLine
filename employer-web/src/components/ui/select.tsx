import * as React from 'react'
import { cn } from '@/lib/utils'

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, ...props }, ref) => (
    <select
      ref={ref}
      className={cn('block w-full min-h-12 cursor-pointer rounded-lg border border-accent/60 bg-transparent px-3.5 text-base text-foreground hover:border-accent aria-[invalid=true]:border-2 aria-[invalid=true]:border-danger aria-[invalid=true]:bg-danger-soft', className)}
      {...props}
    />
  ),
)
Select.displayName = 'Select'
