import { api } from './api'

export type AppStatus = 'applied' | 'screening' | 'hired' | 'rejected' | 'withdrawn' | 'completed' | 'left_early'

export type Applicant = {
  id: number; job_id: number; job_title: string; job_code: string; job_daily_wage: number; status: AppStatus
  name: string | null; village: string | null; distance_km: number | null; skills: string[]; iti_verified: boolean
  why_matched: string | null; phone: string | null; applied_at: string
  screening_at: string | null; screening_place: string | null; screening_confirmed: boolean
  agreed_daily_wage: number | null; hired_at: string | null; ended_at: string | null
  agreed_monthly_salary: number | null; job_pay_unit: 'day' | 'month'; job_monthly_salary: number | null
}

export const APP_STATUS: Record<AppStatus, { label: string; tone: string }> = {
  applied: { label: 'Applied', tone: 'text-accent' },
  screening: { label: 'Invited for screening', tone: 'text-warn' },
  hired: { label: 'Hired', tone: 'border-accent bg-accent text-white' },
  rejected: { label: 'Rejected', tone: 'text-danger' },
  withdrawn: { label: 'Worker withdrew', tone: 'text-muted' },
  completed: { label: 'Work finished', tone: 'text-foreground' },
  left_early: { label: 'Left early', tone: 'text-foreground' },
}

export const fetchApplicants = (jobId?: string, status?: string) => {
  const q = new URLSearchParams()
  if (jobId) q.set('job_id', jobId)
  if (status) q.set('status', status)
  return api<Applicant[]>(`/applications${q.size ? `?${q}` : ''}`)
}

/** Times are stored in UTC and shown in IST. */
export const formatIST = (iso: string) =>
  new Date(iso).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', hour12: true })
