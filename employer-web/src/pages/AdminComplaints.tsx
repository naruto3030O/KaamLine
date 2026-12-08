import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import { Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { api, ApiError } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { fetchAdminComplaints, KIND_LABEL, shortDate, STATUS_TONE, type AdminComplaint } from '@/lib/complaints'

function Row({ c }: { c: AdminComplaint }) {
  const qc = useQueryClient()
  const done = () => qc.invalidateQueries({ queryKey: ['admin-complaints'] })
  const post = (path: string) => api(path, { method: 'POST', prefix: 'admin' })
  const resolve = useMutation({ mutationFn: () => post(`/complaints/${c.id}/resolve`), onSuccess: done })
  const dismiss = useMutation({ mutationFn: () => post(`/complaints/${c.id}/dismiss`), onSuccess: done })
  const verify = useMutation({ mutationFn: () => post(`/employers/${c.employer.id}/verify`), onSuccess: done })
  const suspend = useMutation({ mutationFn: () => post(`/employers/${c.employer.id}/suspend`), onSuccess: done })
  const err = [resolve, dismiss, verify, suspend].map((m) => m.error).find(Boolean)
  const busy = [resolve, dismiss, verify, suspend].some((m) => m.isPending)
  const s = STATUS_TONE[c.status]
  const suspended = c.employer.verification === 'suspended'
  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-semibold">{KIND_LABEL[c.kind]}</h2>
        <span className={`rounded-full px-3 py-0.5 text-sm font-semibold ${s.tone}`}>{s.label}</span>
      </div>
      <p className="mt-1 text-sm text-muted">{c.job_title} (Job {c.job_code}) · reported by {c.worker_name ?? 'a worker'} · {shortDate(c.created_at)}</p>
      <p className="mt-3 rounded-lg bg-background p-3 text-sm">{c.note ?? 'No details given.'}</p>
      {c.employer_reply && <div className="mt-3 border-l-4 border-accent pl-3"><p className="text-sm font-semibold">Employer replied</p><p className="text-sm">{c.employer_reply}</p></div>}
      <p className="mt-3 text-sm">
        <strong>{c.employer.business_name}</strong> · trust {c.employer.trust_score}/100 ·{' '}
        <span className={suspended ? 'font-semibold text-danger' : ''}>{c.employer.verification}</span>
        {c.money_complainants > 0 && <> · {c.money_complainants} {c.money_complainants === 1 ? 'worker has' : 'workers have'} open money complaints</>}
      </p>
      {err && <p role="alert" className="mt-2 text-sm text-danger">{err instanceof ApiError ? err.message : 'Something went wrong.'}</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        {c.status === 'open' && <><Button onClick={() => resolve.mutate()} disabled={busy}>Resolve</Button><Button variant="outline" onClick={() => dismiss.mutate()} disabled={busy}>Dismiss</Button></>}
        {suspended
          ? <Button variant="outline" onClick={() => verify.mutate()} disabled={busy}>Restore employer (mark verified)</Button>
          : <Button variant="outline" onClick={() => suspend.mutate()} disabled={busy}>Suspend employer</Button>}
      </div>
    </Card>
  )
}

export default function AdminComplaints() {
  const { employer } = useAuth()
  const [status, setStatus] = useState('open')
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['admin-complaints', status], queryFn: () => fetchAdminComplaints(status), enabled: employer?.role === 'admin' })
  if (employer && employer.role !== 'admin') return <Navigate to="/dashboard" replace />
  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold">All complaints</h1>
      <p className="mb-4 text-muted">Resolve or dismiss complaints. Two different workers with open money complaints suspend an employer automatically; restore them here if the complaints do not stand.</p>
      <div className="mb-4 max-w-xs"><Field id="cstatus" label="Show"><Select id="cstatus" value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="open">Open</option><option value="">All</option><option value="resolved">Resolved</option><option value="dismissed">Dismissed</option></Select></Field></div>
      {isPending && <p className="text-muted" role="status">Loading complaints…</p>}
      {isError && <Card className="border-danger/30 bg-danger-soft"><p role="alert" className="text-danger">Could not load complaints.</p><Button variant="outline" className="mt-3" onClick={() => refetch()}>Try again</Button></Card>}
      {data?.length === 0 && <Card className="text-center"><h2 className="font-semibold">Nothing here</h2><p className="mt-1 text-muted">No complaints match this filter.</p></Card>}
      <div className="space-y-4">{data?.map((c) => <Row key={c.id} c={c} />)}</div>
    </div>
  )
}
