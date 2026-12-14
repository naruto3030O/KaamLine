import * as RSelect from '@radix-ui/react-select'
import { Check, ChevronDown } from 'lucide-react'
import * as React from 'react'
import { cn } from '@/lib/utils'

/**
 * A dropdown in the site's own look (the same list as the language menu), used exactly like a native
 * <select>: <option> children, `value` + `onChange`, or react-hook-form's `register`.
 *
 * A hidden native select stays underneath, so forms, `register`, `setValue` and `reset` keep working:
 * whatever sets that select's value also updates the visible button.
 */
type Opt = { value: string; label: React.ReactNode; disabled?: boolean }

// Radix does not allow an empty value, so "" (Choose…, All) travels as this.
const EMPTY = '__kl_empty__'
const toRadix = (v: string) => (v === '' ? EMPTY : v)
const fromRadix = (v: string) => (v === EMPTY ? '' : v)

function readOptions(children: React.ReactNode): Opt[] {
  const out: Opt[] = []
  React.Children.forEach(children, (child) => {
    if (!React.isValidElement(child)) return
    const el = child as React.ReactElement<{ value?: unknown; children?: React.ReactNode; disabled?: boolean }>
    if (el.type === React.Fragment) { out.push(...readOptions(el.props.children)); return }
    if (el.type === 'option') out.push({ value: String(el.props.value ?? ''), label: el.props.children, disabled: el.props.disabled })
  })
  return out
}

const valueSetter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')!

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, children, value, defaultValue, onChange, onBlur, id, name, disabled, required, ...rest }, ref) => {
    const options = readOptions(children)
    const native = React.useRef<HTMLSelectElement | null>(null)
    const [current, setCurrent] = React.useState(String(value ?? defaultValue ?? options[0]?.value ?? ''))
    React.useEffect(() => { if (value !== undefined) setCurrent(String(value)) }, [value])

    const setNative = React.useCallback((el: HTMLSelectElement | null) => {
      native.current = el
      if (el && !(el as HTMLSelectElement & { klWatched?: boolean }).klWatched) {
        // When anything sets the hidden select's value (setValue, reset), show it on the button too.
        Object.defineProperty(el, 'value', {
          configurable: true,
          get() { return valueSetter.get!.call(el) },
          set(v) { valueSetter.set!.call(el, v); setCurrent(String(v ?? '')) },
        })
        ;(el as HTMLSelectElement & { klWatched?: boolean }).klWatched = true
        if (value === undefined && el.value !== '') setCurrent(el.value)
      }
      if (typeof ref === 'function') ref(el)
      else if (ref) ref.current = el
    }, [ref, value])

    const choose = (radixValue: string) => {
      const v = fromRadix(radixValue)
      const el = native.current
      if (el) valueSetter.set!.call(el, v)
      setCurrent(v)
      if (el) onChange?.({ target: el, currentTarget: el, type: 'change' } as unknown as React.ChangeEvent<HTMLSelectElement>)
    }

    const invalid = rest['aria-invalid'] === true || rest['aria-invalid'] === 'true'
    const selected = options.find((o) => o.value === current)

    return (
      <>
        <select ref={setNative} name={name} defaultValue={value === undefined ? defaultValue : String(value)}
          aria-hidden tabIndex={-1} className="sr-only" required={required} disabled={disabled}>
          {options.map((o) => <option key={o.value} value={o.value}>{typeof o.label === 'string' ? o.label : o.value}</option>)}
        </select>
        <RSelect.Root value={toRadix(current)} onValueChange={choose} disabled={disabled}
          onOpenChange={(open) => { if (!open && native.current) onBlur?.({ target: native.current, type: 'blur' } as unknown as React.FocusEvent<HTMLSelectElement>) }}>
          <RSelect.Trigger id={id} aria-invalid={rest['aria-invalid']} aria-describedby={rest['aria-describedby']} aria-label={rest['aria-label']}
            className={cn('group flex w-full min-h-12 cursor-pointer items-center justify-between gap-2 rounded-lg border border-accent/60 bg-transparent px-3.5 text-left text-base text-foreground outline-none hover:border-accent focus-visible:ring-2 focus-visible:ring-accent data-[state=open]:border-accent disabled:cursor-not-allowed disabled:opacity-50',
              invalid && 'border-2 border-danger bg-danger-soft', className)}>
            <span className="truncate">{selected?.label ?? ''}</span>
            <ChevronDown size={18} aria-hidden className="shrink-0 text-accent transition-transform duration-200 group-data-[state=open]:rotate-180 motion-reduce:transition-none" />
          </RSelect.Trigger>
          <RSelect.Portal>
            <RSelect.Content position="popper" sideOffset={6} collisionPadding={12}
              className="z-[60] max-h-[min(22rem,var(--radix-select-content-available-height))] min-w-[var(--radix-select-trigger-width)] overflow-hidden rounded-[1.25rem] border border-accent/15 bg-[#fffaf7] p-1.5 shadow-[0_20px_50px_rgba(120,40,30,.18)] [animation:fade-in_140ms_ease-out]">
              <RSelect.Viewport>
                {options.map((o) => (
                  <RSelect.Item key={o.value} value={toRadix(o.value)} disabled={o.disabled}
                    className="flex min-h-11 cursor-pointer items-center gap-3 rounded-xl px-3 text-[0.975rem] text-accent outline-none select-none data-[highlighted]:bg-accent-soft data-[state=checked]:font-semibold data-[disabled]:opacity-40">
                    <RSelect.ItemText>{o.label}</RSelect.ItemText>
                    <RSelect.ItemIndicator className="ml-auto"><Check size={16} aria-hidden /></RSelect.ItemIndicator>
                  </RSelect.Item>
                ))}
              </RSelect.Viewport>
            </RSelect.Content>
          </RSelect.Portal>
        </RSelect.Root>
      </>
    )
  },
)
Select.displayName = 'Select'
