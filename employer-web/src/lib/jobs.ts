import { api } from './api'

export type Job = {
  id: number; job_code: string; title: string; category: string; description: string
  daily_wage: number; pay_cycle: string; hours_per_day: number; days_per_week: number
  start_date: string; end_date: string | null; openings: number; pincode: string
  apply_by: string | null; applications_open: boolean; place: string
  pay_unit: 'day' | 'month'; monthly_salary: number | null; job_length: 'short' | 'seasonal' | 'long_term'
  payment_method: 'cash' | 'upi' | 'bank' | null; training_given: boolean; pf_esi: boolean
  village: string; district: string; state: string; lat: number; lng: number
  benefits: string[]; status: 'draft' | 'in_review' | 'published' | 'rejected' | 'closed'
  risk_score: number; risk_reasons: string[]; created_at: string; published_at: string | null
  sms_preview: string
  alerts_sent: number
  funnel: { alerts: number; applied: number; screening: number; hired: number }
}

/** One locality inside a PIN code. `village` is the PIN code's best-known locality, `place` the one shown. */
export type PinResult = { pincode: string; place: string; village: string; district: string; state: string; lat: number; lng: number }

export const CATEGORIES = [
  ['farm', 'Farm work'], ['construction', 'Construction'], ['factory', 'Factory'], ['shop', 'Shop'],
  ['delivery', 'Delivery'], ['driving', 'Driving'], ['electrical', 'Electrical'], ['plumbing', 'Plumbing'],
  ['tailoring', 'Tailoring'], ['domestic', 'Domestic work'], ['other', 'Other'],
] as const

export const PAY_CYCLES = [['daily', 'Daily'], ['weekly', 'Weekly'], ['monthly', 'Monthly']] as const
export const BENEFITS = [['food', 'Food'], ['stay', 'Stay'], ['transport', 'Transport']] as const

export const categoryLabel = (c: string) => CATEGORIES.find(([k]) => k === c)?.[1] ?? c
export const payCycleLabel = (c: string) => PAY_CYCLES.find(([k]) => k === c)?.[1] ?? c
export const benefitLabel = (c: string) => BENEFITS.find(([k]) => k === c)?.[1] ?? c

export const STATUS_LABEL: Record<Job['status'], { label: string; tone: string }> = {
  draft: { label: 'Draft', tone: 'text-muted' },
  in_review: { label: 'Under review', tone: 'text-warn' },
  published: { label: 'Published', tone: 'text-accent' },
  rejected: { label: 'Rejected', tone: 'text-danger' },
  closed: { label: 'Closed', tone: 'text-muted' },
}

export const fetchJobs = () => api<Job[]>('/jobs')
export const fetchJob = (id: string) => api<Job>(`/jobs/${id}`)
export const searchPins = (q: string) => api<PinResult[]>(`/pincodes?q=${encodeURIComponent(q)}`)

export type SubmitResult = { status: Job['status']; risk_score: number; risk_reasons: string[]; alerts_sent: number; job: Job }
export type ReviewJob = Job & { employer: { id: number; business_name: string; verification: string; trust_score: number } }
