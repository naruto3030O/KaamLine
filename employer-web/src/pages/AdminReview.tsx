import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, ApiError } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { categoryLabel, type ReviewJob } from '@/lib/jobs'

function ReviewCard({ job }: { job: ReviewJob }) {
  const qc = useQueryClient()
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const done = () => qc.invalidateQueries({ queryKey: ['review-queue'] })
  const approve = useMutation({ mutationFn: () => api(`/jobs/${job.id}/approve`, { method: 'POST', prefix: 'admin' }), onSuccess: done })
  const reject = useMutation({ mutationFn: () => api(`/jobs/${job.id}/reject`, { method: 'POST', prefix: 'admin', json: { reason } }), onSuccess: done })
  const err = (approve.error ?? reject.error)
  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-semibold">{job.title}</h2>
        <span className="rounded-full bg-warn-soft px-3 py-0.5 text-sm font-semibold text-warn">Risk {job.risk_score}/100</span>
      </div>
      <p className="mt-1 text-sm text-muted">
        {job.employer.business_name} ({job.employer.verification}, trust {job.employer.trust_score}) · {categoryLabel(job.category)} · ₹{job.daily_wage}/day · {job.village} · Job {job.job_code}
      </p>
      <p className="mt-3 whitespace-pre-wrap rounded-lg bg-background p-3 text-sm">{job.description}</p>
      <p className="mt-3 text-sm font-semibold">Flagged because</p>
      <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">{job.risk_reasons.map((r) => <li key={r}>{r}</li>)}</ul>
      {err && <p role="alert" className="mt-3 text-sm text-danger">{err instanceof ApiError ? err.message : 'Something went wrong.'}</p>}
      {rejecting ? (
        <div className="mt-4 space-y-2">
          <label htmlFor={`reason-${job.id}`} className="block text-sm font-medium">Reason for rejecting <span className="font-normal text-muted">(optional, shown to the employer)</span></label>
          <Input id={`reason-${job.id}`} value={reason} onChange={(e) => setReason(e.target.value)} maxLength={200} />
          <div className="flex gap-2">
            <Button onClick={() => reject.mutate()} disabled={reject.isPending}>{reject.isPending ? 'Rejecting…' : 'Confirm reject'}</Button>
            <Button variant="outline" onClick={() => setRejecting(false)}>Cancel</Button>
          </div>
        </div>
      ) : (
        <div className="mt-4 flex gap-2">
          <Button onClick={() => approve.mutate()} disabled={approve.isPending}>{approve.isPending ? 'Approving…' : 'Approve and publish'}</Button>
          <Button variant="outline" onClick={() => setRejecting(true)}>Reject</Button>
        </div>
      )}
    </Card>
  )
}

export default function AdminReview() {
  const { employer } = useAuth()
  const { data, isPending, isError, refetch } = useQuery({
    queryKey: ['review-queue'], queryFn: () => api<ReviewJob[]>('/review-queue', { prefix: 'admin' }), enabled: employer?.role === 'admin',
  })
  if (employer && employer.role !== 'admin') return <Navigate to="/dashboard" replace />
  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold">Review queue</h1>
      <p className="mb-4 text-muted">Jobs the listing check could not clear on its own.</p>
      {isPending && <p className="text-muted" role="status">Loading the queue…</p>}
      {isError && <Card className="border-danger/30 bg-danger-soft"><p role="alert" className="text-danger">Could not load the review queue.</p><Button variant="outline" className="mt-3" onClick={() => refetch()}>Try again</Button></Card>}
      {data?.length === 0 && <Card className="text-center"><h2 className="font-semibold">Nothing to review</h2><p className="mt-1 text-muted">New borderline jobs will appear here.</p></Card>}
      <div className="space-y-4">{data?.map((j) => <ReviewCard key={j.id} job={j} />)}</div>
    </div>
  )
}
