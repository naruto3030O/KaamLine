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
  business_name: z.string().trim().min(1, 'Enter your business name'),
  contact_name: z.string().trim().min(1, 'Enter the contact person’s name'),
  phone: z.string().regex(/^(\+?91[\s-]?)?0?[6-9]\d{4}[\s-]?\d{5}$/, 'Enter a valid 10-digit mobile number'),
  email: z.string().trim().email('Enter a valid email address'),
  password: z.string().min(8, 'Use at least 8 characters').max(64, 'Use at most 64 characters')
    .refine((p) => new TextEncoder().encode(p).length <= 72, 'Too long. Use fewer Hindi letters'),
  udyam_or_gst: z.string().optional(),
})
type Form = z.infer<typeof schema>

export default function Signup() {
  const { employer, signIn } = useAuth()
  const navigate = useNavigate()
  const [serverError, setServerError] = useState('')
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Form>({ resolver: zodResolver(schema) })

  if (employer) return <Navigate to="/dashboard" replace />

  const onSubmit = handleSubmit(async (values) => {
    setServerError('')
    try {
      const res = await api<{ token: string; employer: Employer }>('/signup', { method: 'POST', json: values })
      signIn(res.token, res.employer)
      navigate('/dashboard', { replace: true })
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : 'Something went wrong. Please try again.')
    }
  })

  return (
    <AuthShell title="Create your employer account" subtitle="Free for employers and workers. You can post a job right after signing up.">
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <Field id="business_name" label="Business name" error={errors.business_name?.message}>
          <Input id="business_name" autoComplete="organization" aria-invalid={!!errors.business_name} {...register('business_name')} />
        </Field>
        <Field id="contact_name" label="Contact person" error={errors.contact_name?.message}>
          <Input id="contact_name" autoComplete="name" aria-invalid={!!errors.contact_name} {...register('contact_name')} />
        </Field>
        <Field id="phone" label="Mobile number" hint="10 digits. We store it as +91…" error={errors.phone?.message}>
          <Input id="phone" type="tel" inputMode="tel" autoComplete="tel" aria-invalid={!!errors.phone} {...register('phone')} />
        </Field>
        <Field id="email" label="Email" error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" aria-invalid={!!errors.email} {...register('email')} />
        </Field>
        <Field id="password" label="Password" hint="8 to 64 characters." error={errors.password?.message}>
          <Input id="password" type="password" autoComplete="new-password" aria-invalid={!!errors.password} {...register('password')} />
        </Field>
        <Field id="udyam_or_gst" label="Udyam or GST number" optional hint="Adding it helps us verify your business faster.">
          <Input id="udyam_or_gst" {...register('udyam_or_gst')} />
        </Field>
        {serverError && <p role="alert" className="rounded-lg bg-danger-soft p-3 text-sm text-danger">{serverError}</p>}
        <Button type="submit" className="w-full" disabled={isSubmitting}>{isSubmitting ? 'Creating account…' : 'Create account'}</Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">Already registered? <Link className="font-semibold text-accent underline" to="/login">Log in</Link></p>
    </AuthShell>
  )
}
