import { zodResolver } from '@hookform/resolvers/zod'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { Field } from '@/components/field'
import { PinMap } from '@/components/pin-map'
import { PinPicker } from '@/components/pin-picker'
import { SmsBubble } from '@/components/sms-bubble'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'
import { api } from '@/lib/api'
import { POST_MIN_TRUST, useAuth } from '@/lib/auth'
import { useDemoFill } from '@/lib/demo'
import { useErrorText, useI18n, type MsgKey } from '@/lib/i18n'
import { BENEFITS, CATEGORIES, PAY_CYCLES, searchPins, type Job, type PinResult } from '@/lib/jobs'

// Dates are compared as YYYY-MM-DD in the browser's own day (India for our users).
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const today = () => iso(new Date())
const dayBefore = (s: string) => { const d = new Date(`${s}T12:00:00`); d.setDate(d.getDate() - 1); return iso(d) }
type T = (k: MsgKey) => string

const makeSchema = (t: T) => z.object({
  category: z.string().min(1, t('errCategory')),
  title: z.string().trim().min(3, t('errTitleMin')).max(80, t('errTitleMax')),
  description: z.string().trim().min(10, t('errDescMin')).max(1000, t('errDescMax')),
  openings: z.number({ error: t('errOpeningsReq') }).int(t('errWhole')).min(1, t('errOpeningsMin')).max(500, t('errOpeningsMax')),
  daily_wage: z.number({ error: t('errWageReq') }).int(t('errWageWhole')).min(1, t('errWageMin')),
  pay_cycle: z.string().min(1, t('errPay')),
  hours_per_day: z.number({ error: t('errHoursReq') }).gt(0, t('errHoursMin')).max(12, t('errHoursMax')),
  days_per_week: z.number({ error: t('errDaysReq') }).int(t('errDaysWhole')).min(1, t('errDaysMin')).max(6, t('errDaysMax')),
  start_date: z.string().min(1, t('errStart')).refine((d) => d >= today(), t('errStartPast')),
  end_date: z.string().optional(),
  apply_by: z.string().min(1, t('errApplyBy')).refine((d) => d >= today(), t('errApplyByPast')),
  place: z.string().optional(),
  benefits: z.array(z.string()),
  pincode: z.string().regex(/^\d{6}$/, t('errPin')),
}).refine((v) => !v.end_date || !v.start_date || v.end_date >= v.start_date, { path: ['end_date'], message: t('errEndBefore') })
  .refine((v) => !v.apply_by || !v.start_date || v.apply_by < v.start_date, { path: ['apply_by'], message: t('errApplyByAfterStart') })
type Form = z.infer<ReturnType<typeof makeSchema>>

const STEPS: { title: MsgKey; fields: (keyof Form)[] }[] = [
  { title: 'stepWork', fields: ['category', 'title', 'description', 'openings'] },
  { title: 'stepPay', fields: ['daily_wage', 'pay_cycle', 'hours_per_day', 'days_per_week', 'start_date', 'end_date', 'apply_by', 'benefits'] },
  { title: 'stepPlace', fields: ['pincode'] },
]

export default function PostJob() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { employer } = useAuth()
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const [step, setStep] = useState(0)
  const [pin, setPin] = useState<PinResult | null>(null)
  const [serverError, setServerError] = useState('')
  const schema = useMemo(() => makeSchema(t), [lang]) // eslint-disable-line react-hooks/exhaustive-deps
  const { register, handleSubmit, trigger, setValue, getValues, watch, clearErrors, formState: { errors, isSubmitting } } = useForm<Form>({
    resolver: zodResolver(schema), defaultValues: { benefits: [], pay_cycle: 'weekly', days_per_week: 6, hours_per_day: 8, category: '', pincode: '', place: '' },
  })
  register('pincode')
  register('place')
  // Dev Mode: fill every step at once and pick the PIN, then start again at step 1.
  useDemoFill('job', async (v) => {
    for (const [k, val] of Object.entries(v)) if (k !== 'pincode') setValue(k as keyof Form, val as never)
    clearErrors(); setServerError(''); setStep(0)
    const found = (await searchPins(String(v.pincode))).find((p) => p.pincode === v.pincode)
    if (found) { setPin(found); setValue('pincode', found.pincode); setValue('place', found.place) }
  })

  const payload = () => {
    const v = getValues()
    return { ...v, end_date: v.end_date || null }
  }
  const pinValue = watch('pincode')
  const startValue = watch('start_date')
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
      setServerError(errorText(e))
    }
  })

  if (employer && employer.role !== 'admin' && employer.trust_score < POST_MIN_TRUST) {
    return (
      <div className="mx-auto max-w-2xl">
        <h1 className="page-title">{t('postJobTitle')}</h1>
        <div className="mt-6 rounded-card border border-danger/40 px-6 py-6">
          <h2 className="font-display text-2xl font-bold text-danger">{t('trustBlockedTitle')}</h2>
          <p className="mt-2 text-muted">{t('trustBlockedBody', { score: employer.trust_score })}</p>
          <Button asChild variant="outline" className="mt-5"><Link to="/complaints">{t('navComplaints')}</Link></Button>
        </div>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="page-title">{t('postJobTitle')}</h1>
      {/* Three real steps, so they are numbered. The line under each fills in as you go. */}
      <ol className="mt-6 grid grid-cols-3 gap-3" aria-label={t('progress')}>
        {STEPS.map((s, i) => (
          <li key={s.title} aria-current={i === step ? 'step' : undefined}
            className={`border-t-2 pt-2 ${i <= step ? 'border-accent' : 'border-accent/20'}`}>
            <span className={`font-display text-2xl italic leading-none ${i <= step ? 'text-coral' : 'text-accent/30'}`} aria-hidden>{i + 1}</span>
            <span className="sr-only">{t('stepOf', { n: i + 1 })}</span>
            <span className={`mt-1 block text-sm ${i === step ? 'font-semibold text-accent' : i < step ? 'text-accent' : 'text-muted'}`}>{t(s.title)}</span>
          </li>
        ))}
      </ol>

      <form onSubmit={save} noValidate className="mt-8 space-y-5">
        <div hidden={step !== 0} className="space-y-4">
          <Field id="category" label={t('typeOfWork')} error={errors.category?.message}>
            <Select id="category" aria-invalid={!!errors.category} {...register('category')}>
              <option value="">{t('choose')}</option>
              {CATEGORIES.map(([k]) => <option key={k} value={k}>{t(`cat.${k}` as MsgKey)}</option>)}
            </Select>
          </Field>
          <Field id="title" label={t('jobTitle')} hint={t('jobTitleHint')} error={errors.title?.message}>
            <Input id="title" aria-invalid={!!errors.title} {...register('title')} />
          </Field>
          <Field id="description" label={t('whatWork')} hint={t('whatWorkHint')} error={errors.description?.message}>
            <Textarea id="description" aria-invalid={!!errors.description} {...register('description')} />
          </Field>
          <Field id="openings" label={t('workersNeeded')} error={errors.openings?.message}>
            <Input id="openings" type="number" inputMode="numeric" min={1} aria-invalid={!!errors.openings} {...register('openings', { valueAsNumber: true })} />
          </Field>
        </div>

        <div hidden={step !== 1} className="space-y-4">
          <Field id="daily_wage" label={t('dailyWage')} hint={t('dailyWageHint')} error={errors.daily_wage?.message}>
            <Input id="daily_wage" type="number" inputMode="numeric" min={1} aria-invalid={!!errors.daily_wage} {...register('daily_wage', { valueAsNumber: true })} />
          </Field>
          <Field id="pay_cycle" label={t('payCycleQ')} error={errors.pay_cycle?.message}>
            <Select id="pay_cycle" {...register('pay_cycle')}>{PAY_CYCLES.map(([k]) => <option key={k} value={k}>{t(`pay.${k}` as MsgKey)}</option>)}</Select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field id="hours_per_day" label={t('hoursPerDay')} error={errors.hours_per_day?.message}>
              <Input id="hours_per_day" type="number" inputMode="decimal" step="0.5" min={0.5} max={12} aria-invalid={!!errors.hours_per_day} {...register('hours_per_day', { valueAsNumber: true })} />
            </Field>
            <Field id="days_per_week" label={t('daysPerWeek')} error={errors.days_per_week?.message}>
              <Input id="days_per_week" type="number" inputMode="numeric" min={1} max={6} aria-invalid={!!errors.days_per_week} {...register('days_per_week', { valueAsNumber: true })} />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field id="start_date" label={t('startDate')} error={errors.start_date?.message}>
              <Input id="start_date" type="date" min={today()} aria-invalid={!!errors.start_date} {...register('start_date')} />
            </Field>
            <Field id="end_date" label={t('endDate')} optional error={errors.end_date?.message}>
              <Input id="end_date" type="date" aria-invalid={!!errors.end_date} {...register('end_date')} />
            </Field>
          </div>
          <Field id="apply_by" label={t('applyBy')} hint={t('applyByHint')} error={errors.apply_by?.message}>
            <Input id="apply_by" type="date" min={today()} max={startValue ? dayBefore(startValue) : undefined}
              aria-invalid={!!errors.apply_by} {...register('apply_by')} />
          </Field>
          <fieldset>
            <legend className="mb-1.5 text-[0.9375rem] text-accent">{t('benefitsProvided')} <span className="font-normal text-muted">{t('optional')}</span></legend>
            <div className="flex flex-wrap gap-3">
              {BENEFITS.map(([k]) => (
                <label key={k} className="flex min-h-11 cursor-pointer items-center gap-2 rounded-full border border-accent/40 px-4 has-[:checked]:border-accent has-[:checked]:text-accent">
                  <input type="checkbox" value={k} className="size-4 accent-accent" {...register('benefits')} /> {t(`ben.${k}` as MsgKey)}
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        <div hidden={step !== 2} className="space-y-4">
          <Field id="pin_search" label={t('whereWork')} error={errors.pincode?.message}>
            <PinPicker selected={pin} invalid={!!errors.pincode} onSelect={(p) => { setPin(p); setValue('place', p.place); setValue('pincode', p.pincode, { shouldValidate: true }) }} />
          </Field>
          {pin && <PinMap lat={pin.lat} lng={pin.lng} label={`${pin.place}, ${pin.district}`} />}
          <section aria-live="polite" className="border-t border-accent/20 pt-5">
            <h2 className="mb-3 text-sm font-semibold text-accent">{t('smsWorkersGet')}</h2>
            {!pinValue && <p className="mt-2 text-sm text-muted">{t('smsChoose')}</p>}
            {pinValue && preview.isPending && <p className="mt-2 text-sm text-muted" role="status">{t('smsPreparing')}</p>}
            {preview.isError && <p className="mt-2 text-sm text-danger" role="alert">{t('smsError')}</p>}
            {preview.data && (
              <>
                <SmsBubble text={preview.data.sms_preview} />
                <p className="mt-2 text-sm text-muted">{t('smsNote')}</p>
              </>
            )}
          </section>
          {serverError && <p role="alert" className="rounded-xl border border-danger/40 p-3 text-sm font-medium text-danger">{serverError}</p>}
        </div>

        <div className="flex justify-between gap-3 border-t border-accent/20 pt-6">
          {step > 0 ? <Button type="button" variant="outline" onClick={() => setStep(step - 1)}>{t('back')}</Button> : <span />}
          {/* Separate keys: React must not turn the clicked Next button into the submit button
              in the same click, or a job with its PIN already chosen is saved straight away. */}
          {step < 2
            ? <Button key="next" type="button" className="min-h-12 px-8" onClick={next}>{t('next')}</Button>
            : <Button key="save" type="submit" className="min-h-12 px-8" disabled={isSubmitting}>{isSubmitting ? t('saving') : t('saveDraft')}</Button>}
        </div>
      </form>
    </div>
  )
}
