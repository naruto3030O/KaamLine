import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { CheckResult } from '@/components/check-result'
import { Funnel } from '@/components/funnel'
import { PinMap } from '@/components/pin-map'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { api, ApiError } from '@/lib/api'
import { benefitLabel, categoryLabel, fetchJob, payCycleLabel, STATUS_LABEL, type Job, type SubmitResult } from '@/lib/jobs'

export default function JobDetail() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const { data: j, isPending, error } = useQuery({ queryKey: ['jobs', id], queryFn: () => fetchJob(id), retry: false })
  const [confirmClose, setConfirmClose] = useState(false)
  const close = useMutation({
    mutationFn: () => api<Job & { applicants_notified: number }>(`/jobs/${id}/close`, { method: 'POST' }),
    onSuccess: (res) => { setConfirmClose(false); qc.setQueryData(['jobs', id], res); qc.invalidateQueries({ queryKey: ['jobs'] }); qc.invalidateQueries({ queryKey: ['applications'] }) },
  })
  const submit = useMutation({
    mutationFn: () => api<SubmitResult>(`/jobs/${id}/submit`, { method: 'POST' }),
    onSuccess: (res) => { qc.setQueryData(['jobs', id], res.job); qc.invalidateQueries({ queryKey: ['jobs'] }) },
  })

  if (isPending) return <p className="text-muted" role="status">Loading job…</p>
  if (error || !j) {
    const notFound = error instanceof ApiError && error.status === 404
    return (
      <Card><p role="alert">{notFound ? 'This job was not found.' : 'Could not load this job.'}</p>
        <Button asChild variant="outline" className="mt-3"><Link to="/jobs">Back to my jobs</Link></Button></Card>
    )
  }
  const s = STATUS_LABEL[j.status]
  const rows: [string, string][] = [
    ['Type of work', categoryLabel(j.category)], ['Workers needed', String(j.openings)],
    ['Daily wage', `₹${j.daily_wage}, paid ${payCycleLabel(j.pay_cycle).toLowerCase()}`],
    ['Hours', `${j.hours_per_day} hours a day, ${j.days_per_week} days a week`],
    ['Dates', `${j.start_date}${j.end_date ? ` to ${j.end_date}` : ' (no end date)'}`],
    ['Benefits', j.benefits.length ? j.benefits.map(benefitLabel).join(', ') : 'None'],
    ['Location', `${j.village}, ${j.district} (${j.pincode})`],
  ]
  return (
    <div className="max-w-2xl space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold">{j.title}</h1>
        <span className={`rounded-full px-3 py-0.5 text-sm font-semibold ${s.tone}`}>{s.label}</span>
      </div>
      {j.status === 'draft' && (
        <Card className="bg-accent-soft">
          <p>This is a draft. Workers are not alerted until you check and publish it.</p>
          {submit.isError && <p role="alert" className="mt-2 text-sm text-danger">{submit.error instanceof ApiError ? submit.error.message : 'Something went wrong. Please try again.'}</p>}
          <Button className="mt-3" onClick={() => submit.mutate()} disabled={submit.isPending}>{submit.isPending ? 'Checking…' : 'Check and publish'}</Button>
        </Card>
      )}
      <CheckResult job={j} />
      {j.status === 'published' && (
        <Card>
          <h2 className="font-semibold">Close this job</h2>
          <p className="mt-1 text-sm text-muted">Stops new alerts. Workers who applied or were invited and are still waiting get an SMS that the job is closed. Hired workers are not affected.</p>
          {close.isError && <p role="alert" className="mt-2 text-sm text-danger">{close.error instanceof ApiError ? close.error.message : 'Something went wrong. Please try again.'}</p>}
          {confirmClose ? (
            <div className="mt-3 flex flex-wrap gap-2">
              <Button onClick={() => close.mutate()} disabled={close.isPending}>{close.isPending ? 'Closing…' : 'Yes, close the job'}</Button>
              <Button variant="outline" onClick={() => setConfirmClose(false)}>Cancel</Button>
            </div>
          ) : <Button variant="outline" className="mt-3" onClick={() => setConfirmClose(true)}>Close job</Button>}
        </Card>
      )}
      {j.status === 'published' && <Card><h2 className="font-semibold">Hiring funnel</h2><Funnel funnel={j.funnel} /><Button asChild variant="outline" className="mt-3"><Link to="/applicants">See applicants</Link></Button></Card>}
      <Card>
        <dl className="grid gap-x-4 gap-y-2 sm:grid-cols-[10rem_1fr]">
          {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-sm text-muted">{k}</dt><dd>{v}</dd></div>))}
        </dl>
        <p className="mt-4 whitespace-pre-wrap border-t border-border pt-3">{j.description}</p>
      </Card>
      {j.status !== 'rejected' && (
      <Card>
        <h2 className="font-semibold">SMS workers will receive (job code {j.job_code})</h2>
        <p className="mt-2 rounded-lg bg-background p-3 font-mono text-sm leading-relaxed" data-testid="sms-preview">{j.sms_preview}</p>
      </Card>
      )}
      <PinMap lat={j.lat} lng={j.lng} label={`${j.village}, ${j.district}`} />
      <Button asChild variant="outline"><Link to="/jobs">Back to my jobs</Link></Button>
    </div>
  )
}
