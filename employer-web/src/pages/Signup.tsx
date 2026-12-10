import { zodResolver } from '@hookform/resolvers/zod'
import { Plus } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { Field } from '@/components/field'
import { PasswordInput } from '@/components/password-input'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, type Employer } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useDemoFill } from '@/lib/demo'
import { useErrorText, useI18n } from '@/lib/i18n'
import { authInput, authLabel } from '@/pages/Login'

/**
 * The register form, in the wide popup (route /signup).
 * Two columns on a computer, one on a phone. Pairs that belong together sit side by side:
 * who you are (business, your name), how we reach you (mobile, email), then the password.
 * GST/Udyam is optional, so it stays a small "+ Add" button until someone wants it.
 */
export function RegisterForm() {
  const { signIn } = useAuth()
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const navigate = useNavigate()
  const [serverError, setServerError] = useState('')
  const [showUdyam, setShowUdyam] = useState(false)
  const schema = useMemo(() => z.object({
    business_name: z.string().trim().min(1, t('errBusiness')),
    contact_name: z.string().trim().min(1, t('errContact')),
    phone: z.string().regex(/^(\+?91[\s-]?)?0?[6-9]\d{4}[\s-]?\d{5}$/, t('errPhone')),
    email: z.string().trim().email(t('errEmail')),
    password: z.string().min(8, t('errPwMin')).max(64, t('errPwMax'))
      .refine((p) => new TextEncoder().encode(p).length <= 72, t('errPwBytes')),
    udyam_or_gst: z.string().optional(),
  }), [lang]) // eslint-disable-line react-hooks/exhaustive-deps
  type Form = z.infer<typeof schema>
  const { register, handleSubmit, setValue, clearErrors, formState: { errors, isSubmitting } } = useForm<Form>({ resolver: zodResolver(schema) })
  useDemoFill('register', (v) => {
    for (const k of ['business_name', 'contact_name', 'phone', 'email', 'password'] as const) setValue(k, String(v[k]))
    clearErrors(); setServerError('')
  })

  const onSubmit = handleSubmit(async (values) => {
    setServerError('')
    try {
      const res = await api<{ token: string; employer: Employer }>('/signup', { method: 'POST', json: values })
      signIn(res.token, res.employer)
      navigate('/dashboard', { replace: true })
    } catch (e) {
      setServerError(errorText(e))
    }
  })

  const desc = (id: keyof Form, hint?: boolean) => (errors[id] ? `${id}-err` : hint ? `${id}-hint` : undefined)

  return (
    <>
      <form onSubmit={onSubmit} noValidate className="grid gap-x-6 gap-y-5 sm:grid-cols-2 sm:px-2">
        <Field id="business_name" label={t('businessName')} error={errors.business_name?.message} labelClassName={authLabel}>
          <Input id="business_name" autoComplete="organization" className={authInput} placeholder={t('businessNameEg')}
            aria-invalid={!!errors.business_name} aria-describedby={desc('business_name')} {...register('business_name')} />
        </Field>
        <Field id="contact_name" label={t('yourName')} error={errors.contact_name?.message} labelClassName={authLabel}>
          <Input id="contact_name" autoComplete="name" className={authInput}
            aria-invalid={!!errors.contact_name} aria-describedby={desc('contact_name')} {...register('contact_name')} />
        </Field>

        <Field id="phone" label={t('mobile')} error={errors.phone?.message} labelClassName={authLabel}>
          <div className="relative">
            <span className="pointer-events-none absolute inset-y-0 left-3.5 flex items-center text-base text-muted" aria-hidden>+91</span>
            <Input id="phone" type="tel" inputMode="numeric" autoComplete="tel-national" className={`${authInput} pl-12`}
              aria-invalid={!!errors.phone} aria-describedby={desc('phone')} {...register('phone')} />
          </div>
        </Field>
        <Field id="email" label={t('email')} error={errors.email?.message} labelClassName={authLabel}>
          <Input id="email" type="email" autoComplete="email" className={authInput}
            aria-invalid={!!errors.email} aria-describedby={desc('email')} {...register('email')} />
        </Field>

        <Field id="password" label={t('password')} hint={t('passwordHintShort')} error={errors.password?.message} labelClassName={authLabel}>
          <PasswordInput id="password" autoComplete="new-password" className={authInput}
            aria-invalid={!!errors.password} aria-describedby={desc('password', true)} {...register('password')} />
        </Field>
        {showUdyam ? (
          <Field id="udyam_or_gst" label={t('udyam')} optional hint={t('udyamHint')} labelClassName={authLabel}>
            <Input id="udyam_or_gst" autoFocus className={authInput} aria-describedby="udyam_or_gst-hint" {...register('udyam_or_gst')} />
          </Field>
        ) : (
          <div className="sm:pt-7">
            <button type="button" onClick={() => setShowUdyam(true)}
              className="inline-flex min-h-12 w-full cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-accent/50 px-3 text-sm text-accent hover:bg-accent-soft">
              <Plus size={18} aria-hidden /> {t('addUdyam')}
            </button>
          </div>
        )}

        {serverError && <p role="alert" className="rounded-xl border border-danger/40 p-3 text-sm font-medium text-danger sm:col-span-2">{serverError}</p>}
        <Button type="submit" className="mt-3 min-h-12 w-full text-base sm:col-span-2" disabled={isSubmitting}>
          {isSubmitting ? t('creatingAccount') : t('createAccount')}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">
        {t('alreadyRegistered')} <Link className="font-medium text-accent underline underline-offset-4" to="/login" replace>{t('logIn')}</Link>
      </p>
    </>
  )
}
