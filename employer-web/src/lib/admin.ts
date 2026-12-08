import { api } from './api'

export type Metric = { value: number | null; n: number; note: string }
export type Metrics = {
  demo_data: boolean
  headline: { median_days_to_hire: Metric; retention_3_months_pct: Metric; fake_listings_blocked: Metric; full_pay_pct: Metric }
  counts: Record<'workers_active' | 'employers' | 'employers_pending' | 'employers_suspended' | 'jobs_open' | 'jobs_in_review' |
    'alerts_sent' | 'applications' | 'hires' | 'complaints_open' | 'fraud_reports', number>
  listing_check_decisions: { publish: number; review: number; reject: number }
}
export type AgentEvent = { id: number; agent: string; action: string; created_at: string; job_code: string | null; summary: string }
export type FraudReport = { id: number; suspect_number: string; note: string | null; created_at: string; reported_by: string; reports_for_number: number }
export type AdminEmployer = {
  id: number; business_name: string; contact_name: string; email: string; phone: string; udyam_or_gst: string | null
  verification: 'pending' | 'verified' | 'suspended'; trust_score: number; created_at: string; open_jobs: number; open_complaints: number
}
export type AdminWorker = { id: number; name: string | null; phone: string; status: string; skills: string[]; village: string | null; iti_verified: boolean }

const admin = { prefix: 'admin' as const }
export const fetchMetrics = () => api<Metrics>('/metrics', admin)
export const fetchEvents = (after?: number) => api<AgentEvent[]>(`/agent-events${after !== undefined ? `?after=${after}` : ''}`, admin)
export const fetchFraud = () => api<FraudReport[]>('/fraud-reports', admin)
export const fetchEmployers = (v: string) => api<AdminEmployer[]>(`/employers${v ? `?verification=${v}` : ''}`, admin)
export const searchWorkers = (q: string) => api<AdminWorker[]>(`/workers?q=${encodeURIComponent(q)}`, admin)
export const adminPost = <T,>(path: string, json?: unknown) => api<T>(path, { method: 'POST', prefix: 'admin', json })

export const AGENT_LABEL: Record<string, string> = {
  listing_check: 'Listing check', matching: 'Matching', consent: 'Consent', followup: 'Follow-up', fraud_shield: 'Fraud shield', signup: 'Sign-up',
}
