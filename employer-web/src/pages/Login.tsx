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

export default function Login() {
  const { employer, signIn } = useAuth()
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const navigate = useNavigate()
  const [serverError, setServerError] = useState('')
  const schema = useMemo(() => z.object({
    email: z.string().trim().email(t('errEmail')),
    password: z.string().min(1, t('errPwEmpty')),
  }), [lang]) // eslint-disable-line react-hooks/exhaustive-deps
  type Form = z.infer<typeof schema>
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Form>({ resolver: zodResolver(schema) })

  if (employer) return <Navigate to="/dashboard" replace />

  const onSubmit = handleSubmit(async (values) => {
    setServerError('')
    try {
      const res = await api<{ token: string; employer: Employer }>('/login', { method: 'POST', json: values })
      signIn(res.token, res.employer)
      navigate('/dashboard', { replace: true })
    } catch (e) {
      setServerError(errorText(e))
    }
  })

  return (
    <AuthShell title={t('logIn')} subtitle={t('loginSub')}>
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <Field id="email" label={t('email')} error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" aria-invalid={!!errors.email} {...register('email')} />
        </Field>
        <Field id="password" label={t('password')} error={errors.password?.message}>
          <Input id="password" type="password" autoComplete="current-password" aria-invalid={!!errors.password} {...register('password')} />
        </Field>
        {serverError && <p role="alert" className="rounded-lg bg-danger-soft p-3 text-sm text-danger">{serverError}</p>}
        <Button type="submit" className="w-full" disabled={isSubmitting}>{isSubmitting ? t('loggingIn') : t('logIn')}</Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">{t('newHere')} <Link className="font-semibold text-accent underline" to="/signup">{t('createAnAccount')}</Link></p>
    </AuthShell>
  )
}
