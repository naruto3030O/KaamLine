import * as Select from '@radix-ui/react-select';
import { Check, ChevronDown } from 'lucide-react';

export type SelectGroup = { label?: string; options: { value: string; label: string; hint?: string }[] };

/**
 * A dropdown in the Kaam Line style: outlined trigger, warm paper list, brick-red highlight.
 * Works with the keyboard and screen readers (Radix Select underneath).
 */
export function ThemedSelect({ value, onChange, groups, ariaLabel, id, variant = 'box', disabled }: {
  value: string; onChange: (v: string) => void; groups: SelectGroup[]; ariaLabel: string; id?: string
  variant?: 'box' | 'inline'; disabled?: boolean
}) {
  const current = groups.flatMap((g) => g.options).find((o) => o.value === value);
  return (
    <Select.Root value={value} onValueChange={onChange} disabled={disabled}>
      <Select.Trigger id={id} aria-label={ariaLabel}
        className={variant === 'box'
          ? 'group flex min-h-11 w-full min-w-0 cursor-pointer items-center justify-between gap-2 rounded-xl border border-[var(--kl-accent)]/40 bg-transparent px-3.5 text-left text-sm text-[var(--kl-ink)] outline-none transition hover:border-[var(--kl-accent)] focus-visible:ring-2 focus-visible:ring-[var(--kl-accent)] data-[state=open]:border-[var(--kl-accent)] disabled:cursor-not-allowed'
          : 'group inline-flex cursor-pointer items-center gap-1 rounded-md text-xs text-[var(--kl-muted)] outline-none hover:text-[var(--kl-accent)] focus-visible:ring-2 focus-visible:ring-[var(--kl-accent)]'}>
        <span className="truncate">
          {current ? <>{current.label}{variant === 'box' && current.hint && <span className="text-[var(--kl-muted)]"> · {current.hint}</span>}</> : <Select.Value />}
        </span>
        <Select.Icon asChild>
          <ChevronDown className="h-4 w-4 shrink-0 text-[var(--kl-accent)] transition-transform duration-200 group-data-[state=open]:rotate-180 motion-reduce:transition-none" aria-hidden />
        </Select.Icon>
      </Select.Trigger>
      <Select.Portal>
        <Select.Content position="popper" sideOffset={6} collisionPadding={12}
          className="z-50 max-h-[min(26rem,var(--radix-select-content-available-height))] min-w-[var(--radix-select-trigger-width)] overflow-hidden rounded-[1.25rem] border border-[var(--kl-line)] bg-[var(--kl-paper)] shadow-[0_20px_50px_rgba(120,40,30,.18)]">
          <Select.Viewport className="p-1.5">
            {groups.map((g, gi) => (
              <Select.Group key={g.label ?? gi}>
                {g.label && <Select.Label className="px-3 pt-2.5 pb-1 text-[11px] font-semibold text-[var(--kl-accent)]">{g.label}</Select.Label>}
                {g.options.map((o) => (
                  <Select.Item key={o.value} value={o.value}
                    className="relative flex min-h-11 cursor-pointer select-none items-center gap-3 rounded-xl py-1.5 pr-9 pl-3 text-sm text-[var(--kl-ink)] outline-none data-[highlighted]:bg-[var(--kl-accent)]/8 data-[state=checked]:font-medium data-[state=checked]:text-[var(--kl-accent)]">
                    <div className="min-w-0">
                      <Select.ItemText>{o.label}</Select.ItemText>
                      {o.hint && <div className="truncate text-xs font-normal text-[var(--kl-muted)]">{o.hint}</div>}
                    </div>
                    <Select.ItemIndicator className="absolute right-3"><Check className="h-4 w-4" aria-hidden /></Select.ItemIndicator>
                  </Select.Item>
                ))}
                {gi < groups.length - 1 && <Select.Separator className="mx-3 my-1 h-px bg-[var(--kl-line)]" />}
              </Select.Group>
            ))}
          </Select.Viewport>
        </Select.Content>
      </Select.Portal>
    </Select.Root>
  );
}
