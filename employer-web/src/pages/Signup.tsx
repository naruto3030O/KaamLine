import { zodResolver } from '@hookform/resolvers/zod'
import { useMemo, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { AuthShell } from '@/components/auth-shell'
import { Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, type Employer } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useErrorText, useI18n } from '@/lib/i18n'

export default function Signup() {
  const { employer, signIn } = useAuth()
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const navigate = useNavigate()
  const [serverError, setServerError] = useState('')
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
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Form>({ resolver: zodResolver(schema) })

  if (employer) return <Navigate to="/dashboard" replace />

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

  return (
    <AuthShell title={t('signupTitle')} subtitle={t('signupSub')}>
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <Field id="business_name" label={t('businessName')} error={errors.business_name?.message}>
          <Input id="business_name" autoComplete="organization" aria-invalid={!!errors.business_name} {...register('business_name')} />
        </Field>
        <Field id="contact_name" label={t('contactPerson')} error={errors.contact_name?.message}>
          <Input id="contact_name" autoComplete="name" aria-invalid={!!errors.contact_name} {...register('contact_name')} />
        </Field>
        <Field id="phone" label={t('mobile')} hint={t('mobileHint')} error={errors.phone?.message}>
          <Input id="phone" type="tel" inputMode="tel" autoComplete="tel" aria-invalid={!!errors.phone} {...register('phone')} />
        </Field>
        <Field id="email" label={t('email')} error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" aria-invalid={!!errors.email} {...register('email')} />
        </Field>
        <Field id="password" label={t('password')} hint={t('passwordHint')} error={errors.password?.message}>
          <Input id="password" type="password" autoComplete="new-password" aria-invalid={!!errors.password} {...register('password')} />
        </Field>
        <Field id="udyam_or_gst" label={t('udyam')} optional hint={t('udyamHint')}>
          <Input id="udyam_or_gst" {...register('udyam_or_gst')} />
        </Field>
        {serverError && <p role="alert" className="rounded-lg bg-danger-soft p-3 text-sm text-danger">{serverError}</p>}
        <Button type="submit" className="w-full" disabled={isSubmitting}>{isSubmitting ? t('creatingAccount') : t('createAccount')}</Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">{t('alreadyRegistered')} <Link className="font-semibold text-accent underline" to="/login">{t('logIn')}</Link></p>
    </AuthShell>
  )
}
