import * as React from 'react'
import { cn } from '@/lib/utils'

/**
 * Error state does not rely on colour alone (the brand colour is already red):
 * a tinted fill, a thicker border, and an icon plus text under the field (see Field).
 */
export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        'block w-full min-h-12 rounded-lg border border-accent/60 bg-transparent px-3.5 text-base text-foreground placeholder:text-muted/70 hover:border-accent',
        'aria-[invalid=true]:border-2 aria-[invalid=true]:border-danger aria-[invalid=true]:bg-danger-soft',
        className,
      )}
      {...props}
    />
  ),
)
Input.displayName = 'Input'
