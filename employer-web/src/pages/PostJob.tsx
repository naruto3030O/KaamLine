import { zodResolver } from '@hookform/resolvers/zod'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { Field } from '@/components/field'
import { PinMap } from '@/components/pin-map'
import { PinPicker } from '@/components/pin-picker'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { api, ApiError } from '@/lib/api'
import { BENEFITS, CATEGORIES, PAY_CYCLES, type Job, type PinResult } from '@/lib/jobs'

const num = (label: string) => z.number({ error: `Enter ${label}` })
const today = () => new Date().toISOString().slice(0, 10)

const schema = z.object({
  category: z.string().min(1, 'Choose the type of work'),
  title: z.string().trim().min(3, 'Title needs at least 3 characters').max(80, 'Keep the title under 80 characters'),
  description: z.string().trim().min(10, 'Describe the work in at least 10 characters').max(1000, 'Keep it under 1000 characters'),
  openings: num('how many workers you need').int('Whole numbers only').min(1, 'At least 1').max(500, 'At most 500'),
  daily_wage: num('the daily wage in rupees').int('Whole rupees only').min(1, 'Wage must be more than 0'),
  pay_cycle: z.string().min(1, 'Choose how often you pay'),
  hours_per_day: num('hours per day').gt(0, 'More than 0 hours').max(12, 'At most 12 hours'),
  days_per_week: num('days per week').int('Whole days only').min(1, 'At least 1 day').max(6, 'At most 6 days'),
  start_date: z.string().min(1, 'Choose a start date').refine((d) => d >= today(), 'Start date cannot be in the past'),
  end_date: z.string().optional(),
  benefits: z.array(z.string()),
  pincode: z.string().regex(/^\d{6}$/, 'Choose the work location from the list'),
}).refine((v) => !v.end_date || !v.start_date || v.end_date >= v.start_date, { path: ['end_date'], message: 'End date cannot be before the start date' })
type Form = z.infer<typeof schema>

const STEPS: { title: string; fields: (keyof Form)[] }[] = [
  { title: 'The work', fields: ['category', 'title', 'description', 'openings'] },
  { title: 'Pay and hours', fields: ['daily_wage', 'pay_cycle', 'hours_per_day', 'days_per_week', 'start_date', 'end_date', 'benefits'] },
  { title: 'Location and preview', fields: ['pincode'] },
]

export default function PostJob() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [step, setStep] = useState(0)
  const [pin, setPin] = useState<PinResult | null>(null)
  const [serverError, setServerError] = useState('')
  const { register, handleSubmit, trigger, setValue, getValues, watch, formState: { errors, isSubmitting } } = useForm<Form>({
    resolver: zodResolver(schema), defaultValues: { benefits: [], pay_cycle: 'weekly', days_per_week: 6, hours_per_day: 8, category: '', pincode: '' },
  })
  register('pincode')

  const payload = () => {
    const v = getValues()
    return { ...v, end_date: v.end_date || null }
  }
  const pinValue = watch('pincode')
  const preview = useQuery({
    queryKey: ['sms-preview', step === 2 ? JSON.stringify(payload()) : null],
    queryFn: () => api<{ sms_preview: string }>('/jobs/sms-preview', { method: 'POST', json: payload() }),
    enabled: step === 2 && !!pinValue, retry: false,
  })

  const next = async () => { if (await trigger(STEPS[step].fields)) setStep(step + 1) }

  const save = handleSubmit(async () => {
    setServerError('')
    try {
      const job = await api<Job>('/jobs', { method: 'POST', json: payload() })
      await qc.invalidateQueries({ queryKey: ['jobs'] })
      navigate(`/jobs/${job.id}`, { replace: true })
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : 'Something went wrong. Please try again.')
    }
  })

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-bold">Post a job</h1>
      <ol className="mt-4 flex gap-2" aria-label="Progress">
        {STEPS.map((s, i) => (
          <li key={s.title} aria-current={i === step ? 'step' : undefined}
            className={`flex-1 rounded-lg border px-3 py-2 text-sm ${i === step ? 'border-accent bg-accent-soft font-semibold text-accent' : i < step ? 'border-accent/40 text-accent' : 'border-border text-muted'}`}>
            <span className="block text-xs">Step {i + 1} of 3</span>{s.title}
          </li>
        ))}
      </ol>

      <form onSubmit={save} noValidate className="mt-6 space-y-4">
        <div hidden={step !== 0} className="space-y-4">
          <Field id="category" label="Type of work" error={errors.category?.message}>
            <Select id="category" aria-invalid={!!errors.category} {...register('category')}>
              <option value="">Choose…</option>
              {CATEGORIES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </Select>
          </Field>
          <Field id="title" label="Job title" hint="Short, like “Mason helper”. Workers see this in the SMS." error={errors.title?.message}>
            <Input id="title" aria-invalid={!!errors.title} {...register('title')} />
          </Field>
          <Field id="description" label="What will the worker do?" hint="Never ask workers for money, and do not add phone numbers or links." error={errors.description?.message}>
            <Textarea id="description" aria-invalid={!!errors.description} {...register('description')} />
          </Field>
          <Field id="openings" label="Workers needed" error={errors.openings?.message}>
            <Input id="openings" type="number" inputMode="numeric" min={1} aria-invalid={!!errors.openings} {...register('openings', { valueAsNumber: true })} />
          </Field>
        </div>

        <div hidden={step !== 1} className="space-y-4">
          <Field id="daily_wage" label="Daily wage (₹)" hint="Whole rupees per day." error={errors.daily_wage?.message}>
            <Input id="daily_wage" type="number" inputMode="numeric" min={1} aria-invalid={!!errors.daily_wage} {...register('daily_wage', { valueAsNumber: true })} />
          </Field>
          <Field id="pay_cycle" label="How often do you pay?" error={errors.pay_cycle?.message}>
            <Select id="pay_cycle" {...register('pay_cycle')}>{PAY_CYCLES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</Select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field id="hours_per_day" label="Hours per day" error={errors.hours_per_day?.message}>
              <Input id="hours_per_day" type="number" inputMode="decimal" step="0.5" min={0.5} max={12} aria-invalid={!!errors.hours_per_day} {...register('hours_per_day', { valueAsNumber: true })} />
            </Field>
            <Field id="days_per_week" label="Days per week" error={errors.days_per_week?.message}>
              <Input id="days_per_week" type="number" inputMode="numeric" min={1} max={6} aria-invalid={!!errors.days_per_week} {...register('days_per_week', { valueAsNumber: true })} />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field id="start_date" label="Start date" error={errors.start_date?.message}>
              <Input id="start_date" type="date" min={today()} aria-invalid={!!errors.start_date} {...register('start_date')} />
            </Field>
            <Field id="end_date" label="End date" optional error={errors.end_date?.message}>
              <Input id="end_date" type="date" aria-invalid={!!errors.end_date} {...register('end_date')} />
            </Field>
          </div>
          <fieldset>
            <legend className="mb-1.5 text-sm font-medium">Benefits provided <span className="font-normal text-muted">(optional)</span></legend>
            <div className="flex flex-wrap gap-3">
              {BENEFITS.map(([k, l]) => (
                <label key={k} className="flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border border-border bg-surface px-3">
                  <input type="checkbox" value={k} className="size-4 accent-accent" {...register('benefits')} /> {l}
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        <div hidden={step !== 2} className="space-y-4">
          <Field id="pin_search" label="Where is the work?" error={errors.pincode?.message}>
            <PinPicker selected={pin} invalid={!!errors.pincode} onSelect={(p) => { setPin(p); setValue('pincode', p.pincode, { shouldValidate: true }) }} />
          </Field>
          {pin && <PinMap lat={pin.lat} lng={pin.lng} label={`${pin.village}, ${pin.district}`} />}
          <Card aria-live="polite">
            <h2 className="font-semibold">SMS workers will receive</h2>
            {!pinValue && <p className="mt-2 text-sm text-muted">Choose a location to see the message.</p>}
            {pinValue && preview.isPending && <p className="mt-2 text-sm text-muted" role="status">Preparing preview…</p>}
            {preview.isError && <p className="mt-2 text-sm text-danger" role="alert">Could not build the preview. Go back and check your answers.</p>}
            {preview.data && (
              <>
                <p className="mt-2 rounded-lg bg-background p-3 font-mono text-sm leading-relaxed" data-testid="sms-preview">{preview.data.sms_preview}</p>
                <p className="mt-2 text-sm text-muted">The distance is worked out for each worker (5.5 km is an example). The real 4-digit job code is assigned when you save.</p>
              </>
            )}
          </Card>
          {serverError && <p role="alert" className="rounded-lg bg-danger-soft p-3 text-sm text-danger">{serverError}</p>}
        </div>

        <div className="flex justify-between gap-3 pt-2">
          {step > 0 ? <Button type="button" variant="outline" onClick={() => setStep(step - 1)}>Back</Button> : <span />}
          {step < 2
            ? <Button type="button" onClick={next}>Next</Button>
            : <Button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Saving…' : 'Save as draft'}</Button>}
        </div>
      </form>
    </div>
  )
}
