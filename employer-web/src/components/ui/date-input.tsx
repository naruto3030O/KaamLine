import * as Popover from '@radix-ui/react-popover'
import { CalendarDays, ChevronLeft, ChevronRight } from 'lucide-react'
import * as React from 'react'
import { DayPicker, type DayButtonProps } from 'react-day-picker'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/**
 * A date (or date and time) field in the site's own look, used exactly like
 * <Input type="date"> or <Input type="datetime-local">: `value` + `onChange`, or react-hook-form's `register`.
 * Values stay in the browser's format ("2026-12-19" or "2026-12-19T10:30"), so nothing else has to change.
 *
 * A hidden native input stays underneath, so forms, `register`, `setValue` and `reset` keep working:
 * whatever sets that input's value also updates the visible button.
 */
type Props = React.InputHTMLAttributes<HTMLInputElement> & { type?: 'date' | 'datetime-local' }

const pad = (n: number) => String(n).padStart(2, '0')
const toIsoDate = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
const parseDate = (s?: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s ?? '')
  return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : undefined
}
const parseTime = (s?: string) => {
  const m = /T(\d{2}):(\d{2})/.exec(s ?? '')
  return m ? { h: Number(m[1]), m: Number(m[2]) } : undefined
}
const valueSetter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!
const HOURS = Array.from({ length: 24 }, (_, i) => i)
const MINUTES = Array.from({ length: 12 }, (_, i) => i * 5)

/** Each day carries data-date="YYYY-MM-DD" so tests (and screen readers through the label) can find it. */
function DayButton({ day, modifiers, ...props }: DayButtonProps) {
  void modifiers
  return <button {...props} data-date={toIsoDate(day.date)} />
}

export const DateInput = React.forwardRef<HTMLInputElement, Props>(
  ({ type = 'date', className, value, defaultValue, onChange, onBlur, id, name, min, max, disabled, required, ...rest }, ref) => {
    const { lang, t } = useI18n()
    const locale = `${lang}-IN`
    const withTime = type === 'datetime-local'
    const native = React.useRef<HTMLInputElement | null>(null)
    const [current, setCurrent] = React.useState(String(value ?? defaultValue ?? ''))
    const [open, setOpen] = React.useState(false)
    React.useEffect(() => { if (value !== undefined) setCurrent(String(value)) }, [value])

    const setNative = React.useCallback((el: HTMLInputElement | null) => {
      native.current = el
      if (el && !(el as HTMLInputElement & { klWatched?: boolean }).klWatched) {
        // When anything sets the hidden input's value (setValue, reset), show it on the button too.
        Object.defineProperty(el, 'value', {
          configurable: true,
          get() { return valueSetter.get!.call(el) },
          set(v) { valueSetter.set!.call(el, v); setCurrent(String(v ?? '')) },
        })
        ;(el as HTMLInputElement & { klWatched?: boolean }).klWatched = true
        if (value === undefined && el.value) setCurrent(el.value)
      }
      if (typeof ref === 'function') ref(el)
      else if (ref) ref.current = el
    }, [ref, value])

    const emit = (v: string) => {
      const el = native.current
      if (el) valueSetter.set!.call(el, v)
      setCurrent(v)
      if (el) onChange?.({ target: el, currentTarget: el, type: 'change' } as unknown as React.ChangeEvent<HTMLInputElement>)
    }

    const date = parseDate(current)
    const time = parseTime(current)
    const minDate = parseDate(typeof min === 'string' ? min : undefined)
    const maxDate = parseDate(typeof max === 'string' ? max : undefined)

    const pickDay = (d?: Date) => {
      if (!d) return
      if (!withTime) { emit(toIsoDate(d)); setOpen(false); return }
      const tm = time ?? { h: 10, m: 0 }
      emit(`${toIsoDate(d)}T${pad(tm.h)}:${pad(tm.m)}`)
    }
    const pickTime = (h: number, m: number) => {
      const d = date ?? minDate ?? new Date()
      emit(`${toIsoDate(d)}T${pad(h)}:${pad(m)}`)
    }

    const label = date
      ? withTime && time
        ? new Date(date.getFullYear(), date.getMonth(), date.getDate(), time.h, time.m)
          .toLocaleString(locale, { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' })
        : date.toLocaleDateString(locale, { day: 'numeric', month: 'short', year: 'numeric' })
      : ''
    const invalid = rest['aria-invalid'] === true || rest['aria-invalid'] === 'true'
    const minutes = time && !MINUTES.includes(time.m) ? [...MINUTES, time.m].sort((a, b) => a - b) : MINUTES
    const cell = (on: boolean) => cn('flex min-h-9 w-full cursor-pointer items-center justify-center rounded-lg text-sm tabular-nums outline-none focus-visible:ring-2 focus-visible:ring-accent',
      on ? 'bg-accent font-semibold text-white' : 'text-foreground hover:bg-accent-soft')

    return (
      <>
        <input ref={setNative} type="hidden" name={name} defaultValue={value === undefined ? (defaultValue as string | undefined) : String(value)} />
        <Popover.Root open={open} onOpenChange={(o) => { setOpen(o); if (!o && native.current) onBlur?.({ target: native.current, type: 'blur' } as unknown as React.FocusEvent<HTMLInputElement>) }}>
          <Popover.Trigger id={id} disabled={disabled} aria-invalid={rest['aria-invalid']} aria-describedby={rest['aria-describedby']}
            aria-required={required} aria-label={rest['aria-label']}
            className={cn('flex w-full min-h-12 cursor-pointer items-center justify-between gap-2 rounded-lg border border-accent/60 bg-transparent px-3.5 text-left text-base outline-none hover:border-accent focus-visible:ring-2 focus-visible:ring-accent data-[state=open]:border-accent disabled:cursor-not-allowed disabled:opacity-50',
              invalid && 'border-2 border-danger bg-danger-soft', className)}>
            <span className={label ? 'text-foreground' : 'text-muted/70'}>{label || t('choose')}</span>
            <CalendarDays size={18} aria-hidden className="shrink-0 text-accent" />
          </Popover.Trigger>
          <Popover.Portal>
            <Popover.Content align="start" sideOffset={6} collisionPadding={12}
              className="z-[60] flex rounded-[1.25rem] border border-accent/15 bg-[#fffaf7] p-3 shadow-[0_20px_50px_rgba(120,40,30,.18)] [animation:fade-in_140ms_ease-out]">
              <DayPicker
                mode="single"
                selected={date}
                onSelect={pickDay}
                defaultMonth={date ?? minDate}
                disabled={[...(minDate ? [{ before: minDate }] : []), ...(maxDate ? [{ after: maxDate }] : [])]}
                startMonth={minDate}
                endMonth={maxDate}
                showOutsideDays={false}
                weekStartsOn={1}
                formatters={{
                  formatCaption: (d) => d.toLocaleDateString(locale, { month: 'long', year: 'numeric' }),
                  formatWeekdayName: (d) => d.toLocaleDateString(locale, { weekday: 'narrow' }),
                }}
                components={{
                  DayButton,
                  Chevron: ({ orientation }) => orientation === 'left' ? <ChevronLeft size={18} aria-hidden /> : <ChevronRight size={18} aria-hidden />,
                }}
                classNames={{
                  root: 'relative',
                  months: 'flex',
                  month: 'space-y-2',
                  month_caption: 'flex h-10 items-center px-2 font-semibold text-accent',
                  caption_label: 'text-[0.975rem]',
                  nav: 'absolute right-0 top-0 flex gap-1',
                  button_previous: 'grid size-10 cursor-pointer place-items-center rounded-full text-accent hover:bg-accent-soft disabled:cursor-default disabled:opacity-30',
                  button_next: 'grid size-10 cursor-pointer place-items-center rounded-full text-accent hover:bg-accent-soft disabled:cursor-default disabled:opacity-30',
                  month_grid: 'border-collapse',
                  weekdays: 'flex',
                  weekday: 'w-10 pb-1 text-center text-xs font-medium text-muted',
                  week: 'flex',
                  day: 'size-10 p-0.5 text-center',
                  day_button: 'size-9 cursor-pointer rounded-full text-sm text-foreground outline-none hover:bg-accent-soft focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:text-muted/40 disabled:hover:bg-transparent',
                  selected: '[&>button]:bg-accent [&>button]:font-semibold [&>button]:text-white [&>button]:hover:bg-accent',
                  today: '[&>button]:font-bold [&>button]:text-accent [&>button]:ring-1 [&>button]:ring-accent/40',
                  disabled: '',
                  outside: 'opacity-0',
                  hidden: 'invisible',
                }}
              />
              {withTime && (
                <div className="ml-3 flex gap-1.5 border-l border-accent/15 pl-3" aria-label={t('whenIndia')}>
                  {[
                    { list: HOURS, on: (v: number) => time?.h === v, pick: (v: number) => pickTime(v, time?.m ?? 0), fmt: (v: number) => pad(v) },
                    { list: minutes, on: (v: number) => time?.m === v, pick: (v: number) => pickTime(time?.h ?? 10, v), fmt: (v: number) => pad(v) },
                  ].map((col, ci) => (
                    <div key={ci} className="flex max-h-[18rem] w-12 flex-col gap-0.5 overflow-y-auto pr-0.5">
                      {col.list.map((v) => (
                        <button key={v} type="button" className={cell(col.on(v))} aria-pressed={col.on(v)} onClick={() => col.pick(v)}>{col.fmt(v)}</button>
                      ))}
                    </div>
                  ))}
                </div>
              )}
            </Popover.Content>
          </Popover.Portal>
        </Popover.Root>
      </>
    )
  },
)
DateInput.displayName = 'DateInput'
