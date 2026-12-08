import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { AuthShell } from '@/components/auth-shell'
import { Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, ApiError, type Employer } from '@/lib/api'
import { useAuth } from '@/lib/auth'

const schema = z.object({
  email: z.string().trim().email('Enter a valid email address'),
  password: z.string().min(1, 'Enter your password'),
})
type Form = z.infer<typeof schema>

export default function Login() {
  const { employer, signIn } = useAuth()
  const navigate = useNavigate()
  const [serverError, setServerError] = useState('')
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Form>({ resolver: zodResolver(schema) })

  if (employer) return <Navigate to="/dashboard" replace />

  const onSubmit = handleSubmit(async (values) => {
    setServerError('')
    try {
      const res = await api<{ token: string; employer: Employer }>('/login', { method: 'POST', json: values })
      signIn(res.token, res.employer)
      navigate('/dashboard', { replace: true })
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : 'Something went wrong. Please try again.')
    }
  })

  return (
    <AuthShell title="Log in" subtitle="Welcome back. Log in to manage your jobs.">
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <Field id="email" label="Email" error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" aria-invalid={!!errors.email} {...register('email')} />
        </Field>
        <Field id="password" label="Password" error={errors.password?.message}>
          <Input id="password" type="password" autoComplete="current-password" aria-invalid={!!errors.password} {...register('password')} />
        </Field>
        {serverError && <p role="alert" className="rounded-lg bg-danger-soft p-3 text-sm text-danger">{serverError}</p>}
        <Button type="submit" className="w-full" disabled={isSubmitting}>{isSubmitting ? 'Logging in…' : 'Log in'}</Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">New here? <Link className="font-semibold text-accent underline" to="/signup">Create an account</Link></p>
    </AuthShell>
  )
}
