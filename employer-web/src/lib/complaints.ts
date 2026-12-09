import { api } from './api'

export type ComplaintKind = 'paid_less' | 'not_paid' | 'unsafe' | 'asked_money' | 'other'
export type Complaint = {
  id: number; kind: ComplaintKind; note: string | null; status: 'open' | 'resolved' | 'dismissed'
  employer_reply: string | null; created_at: string; job_title: string; job_code: string
}
export type AdminComplaint = Complaint & {
  worker_name: string | null; money_complainants: number
  employer: { id: number; business_name: string; verification: 'pending' | 'verified' | 'suspended'; trust_score: number }
}

export const KIND_LABEL: Record<ComplaintKind, string> = {
  paid_less: 'Paid less than promised', not_paid: 'Not paid', unsafe: 'Unsafe work', asked_money: 'Asked the worker for money', other: 'Other problem',
}
export const STATUS_TONE: Record<Complaint['status'], { label: string; tone: string }> = {
  open: { label: 'Open', tone: 'bg-danger-soft text-danger' },
  resolved: { label: 'Resolved', tone: 'bg-accent-soft text-accent' },
  dismissed: { label: 'Dismissed', tone: 'bg-border text-muted' },
}

export const fetchComplaints = () => api<Complaint[]>('/complaints')
export const fetchAdminComplaints = (status: string) => api<AdminComplaint[]>(`/complaints${status ? `?status=${status}` : ''}`, { prefix: 'admin' })
export const shortDate = (iso: string) => new Date(iso).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' })
