import { zodResolver } from '@hookform/resolvers/zod'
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
import { useErrorText, useI18n } from '@/lib/i18n'

/** Shared look for the popup forms: red labels and red-outlined boxes, as in the Figma login. */
export const authLabel = 'text-base font-normal text-accent'
export const authInput = 'border-accent/70'

/** The login form. It lives in the popup over the landing page (route /login). */
export function LoginForm() {
  const { signIn } = useAuth()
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
    <>
      <form onSubmit={onSubmit} noValidate className="space-y-5 sm:px-2">
        <Field id="email" label={t('email')} error={errors.email?.message} labelClassName={authLabel}>
          <Input id="email" type="email" autoComplete="email" className={authInput}
            aria-invalid={!!errors.email} aria-describedby={errors.email ? 'email-err' : undefined} {...register('email')} />
        </Field>
        <Field id="password" label={t('password')} error={errors.password?.message} labelClassName={authLabel}>
          <PasswordInput id="password" autoComplete="current-password" className={authInput}
            aria-invalid={!!errors.password} aria-describedby={errors.password ? 'password-err' : undefined} {...register('password')} />
        </Field>
        {serverError && <p role="alert" className="rounded-xl bg-danger-soft p-3 text-sm font-medium text-danger">{serverError}</p>}
        <Button type="submit" className="!mt-8 min-h-12 w-full text-base" disabled={isSubmitting}>
          {isSubmitting ? t('loggingIn') : t('logIn')}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">
        {t('newHere')} <Link className="font-medium text-accent underline underline-offset-4" to="/signup" replace>{t('registerCta')}</Link>
      </p>
    </>
  )
}
