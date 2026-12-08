import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Lock, MapPin, Phone, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { api, ApiError } from '@/lib/api'
import { APP_STATUS, fetchApplicants, formatIST, type Applicant, type AppStatus } from '@/lib/applicants'
import { categoryLabel, fetchJobs } from '@/lib/jobs'

function ApplicantCard({ a }: { a: Applicant }) {
  const qc = useQueryClient()
  const [panel, setPanel] = useState<'invite' | 'hire' | null>(null)
  const [when, setWhen] = useState('')
  const [place, setPlace] = useState(a.screening_place ?? '')
  const [wage, setWage] = useState(String(a.job_daily_wage))
  const refresh = () => { setPanel(null); qc.invalidateQueries({ queryKey: ['applications'] }); qc.invalidateQueries({ queryKey: ['jobs'] }) }
  const act = (path: string, json?: unknown) => () => api(`/applications/${a.id}/${path}`, { method: 'POST', json })
  const invite = useMutation({ mutationFn: () => act('screening', { screening_at: `${when}:00+05:30`, place })(), onSuccess: refresh })
  const hire = useMutation({ mutationFn: () => act('hire', { agreed_daily_wage: Number(wage) })(), onSuccess: refresh })
  const reject = useMutation({ mutationFn: act('reject'), onSuccess: refresh })
  const end = useMutation({ mutationFn: (leftEarly: boolean) => act('end', { left_early: leftEarly })(), onSuccess: refresh })
  const error = [invite, hire, reject, end].map((m) => m.error).find(Boolean)
  const busy = invite.isPending || hire.isPending || reject.isPending || end.isPending
  const s = APP_STATUS[a.status as AppStatus]
  // "Now" in India time, as the value a datetime-local field expects (the field shows India time, not browser time)
  const minWhen = new Date(Date.now() + 5.5 * 3600_000).toISOString().slice(0, 16)

  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">{a.name ?? 'Worker'}{a.iti_verified && <span className="ml-2 inline-flex items-center gap-1 rounded-full bg-accent-soft px-2 py-0.5 align-middle text-xs font-semibold text-accent"><ShieldCheck size={12} aria-hidden /> ITI verified</span>}</h2>
          <p className="mt-0.5 flex items-center gap-1 text-sm text-muted"><MapPin size={14} aria-hidden /> {a.village ?? 'Village not given'}{a.distance_km !== null && ` · ${a.distance_km} km away`}</p>
        </div>
        <span className={`rounded-full px-3 py-0.5 text-sm font-semibold ${s.tone}`}>{s.label}</span>
      </div>
      <p className="mt-2 text-sm text-muted">For: {a.job_title} (Job {a.job_code})</p>
      {a.skills.length > 0 && <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="Skills">{a.skills.map((k) => <li key={k} className="rounded-full border border-border px-2.5 py-0.5 text-xs">{categoryLabel(k)}</li>)}</ul>}
      {a.why_matched && <p className="mt-3 rounded-lg bg-background p-2.5 text-sm"><span className="font-semibold">Why matched: </span>{a.why_matched}</p>}

      <p className="mt-3 flex items-center gap-2 text-sm" data-testid="phone-line">
        {a.phone ? <><Phone size={14} aria-hidden /> <a className="font-semibold text-accent underline" href={`tel:${a.phone}`}>{a.phone}</a></>
          : <><Lock size={14} aria-hidden /> <span className="text-muted">Phone number is hidden until you invite this worker for screening.</span></>}
      </p>
      {a.screening_at && <p className="mt-2 text-sm"><strong>Screening:</strong> {formatIST(a.screening_at)} IST at {a.screening_place}
        {a.status === 'screening' && <span className={`ml-2 rounded-full px-2 py-0.5 text-xs font-semibold ${a.screening_confirmed ? 'bg-accent-soft text-accent' : 'bg-border text-muted'}`}>{a.screening_confirmed ? 'Worker will come' : 'Waiting for worker’s reply'}</span>}</p>}
      {a.agreed_daily_wage && <p className="mt-2 text-sm"><strong>Agreed wage:</strong> ₹{a.agreed_daily_wage}/day. The worker has this in an SMS receipt.</p>}

      {error && <p role="alert" className="mt-3 rounded-lg bg-danger-soft p-2.5 text-sm text-danger">{error instanceof ApiError ? error.message : 'Something went wrong. Please try again.'}</p>}

      {panel === 'invite' && (
        <form noValidate className="mt-4 space-y-3 rounded-lg border border-border p-3" onSubmit={(e) => { e.preventDefault(); invite.mutate() }}>
          <Field id={`when-${a.id}`} label="Date and time (India time)"><Input id={`when-${a.id}`} type="datetime-local" min={minWhen} required value={when} onChange={(e) => setWhen(e.target.value)} /></Field>
          <Field id={`place-${a.id}`} label="Place" hint="Where the worker should come, e.g. “Site office, Rampur”."><Input id={`place-${a.id}`} required minLength={3} maxLength={200} value={place} onChange={(e) => setPlace(e.target.value)} /></Field>
          <p className="text-sm text-muted">The worker gets an SMS with this. Their phone number becomes visible to you.</p>
          <div className="flex gap-2"><Button type="submit" disabled={busy}>{invite.isPending ? 'Sending…' : 'Send invitation'}</Button><Button type="button" variant="outline" onClick={() => setPanel(null)}>Cancel</Button></div>
        </form>
      )}
      {panel === 'hire' && (
        <form noValidate className="mt-4 space-y-3 rounded-lg border border-border p-3" onSubmit={(e) => { e.preventDefault(); hire.mutate() }}>
          <Field id={`wage-${a.id}`} label="Agreed daily wage (₹)" hint={`Cannot be below the posted wage of ₹${a.job_daily_wage}. The worker gets this as an SMS receipt.`}>
            <Input id={`wage-${a.id}`} type="number" inputMode="numeric" min={a.job_daily_wage} required value={wage} onChange={(e) => setWage(e.target.value)} /></Field>
          <div className="flex gap-2"><Button type="submit" disabled={busy}>{hire.isPending ? 'Hiring…' : 'Confirm hire'}</Button><Button type="button" variant="outline" onClick={() => setPanel(null)}>Cancel</Button></div>
        </form>
      )}

      {!panel && (
        <div className="mt-4 flex flex-wrap gap-2">
          {a.status === 'applied' && <Button onClick={() => setPanel('invite')} disabled={busy}>Invite for screening</Button>}
          {a.status === 'screening' && <>
            <Button onClick={() => setPanel('hire')} disabled={busy}>Hire</Button>
            <Button variant="outline" onClick={() => setPanel('invite')} disabled={busy}>Reschedule</Button>
          </>}
          {(a.status === 'applied' || a.status === 'screening') && <Button variant="outline" onClick={() => reject.mutate()} disabled={busy}>{reject.isPending ? 'Rejecting…' : 'Reject'}</Button>}
          {a.status === 'hired' && <>
            <Button onClick={() => end.mutate(false)} disabled={busy}>{end.isPending ? 'Saving…' : 'Mark work finished'}</Button>
            <Button variant="outline" onClick={() => end.mutate(true)} disabled={busy}>Worker left early</Button>
          </>}
        </div>
      )}
    </Card>
  )
}

export default function Applicants() {
  const [jobId, setJobId] = useState('')
  const [status, setStatus] = useState('')
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: fetchJobs })
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['applications', jobId, status], queryFn: () => fetchApplicants(jobId, status) })
  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold">Applicants</h1>
      <p className="mb-4 text-muted">Workers who said yes to your jobs. A phone number is shown only after you invite a worker for screening.</p>
      <div className="mb-4 grid gap-3 sm:grid-cols-2">
        <Field id="f_job" label="Job"><Select id="f_job" value={jobId} onChange={(e) => setJobId(e.target.value)}>
          <option value="">All jobs</option>{jobs.data?.filter((j) => j.status !== 'draft').map((j) => <option key={j.id} value={j.id}>{j.title} (Job {j.job_code})</option>)}</Select></Field>
        <Field id="f_status" label="Status"><Select id="f_status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All</option>{Object.entries(APP_STATUS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</Select></Field>
      </div>
      {isPending && <p className="text-muted" role="status">Loading applicants…</p>}
      {isError && <Card className="border-danger/30 bg-danger-soft"><p role="alert" className="text-danger">Could not load applicants.</p><Button variant="outline" className="mt-3" onClick={() => refetch()}>Try again</Button></Card>}
      {data?.length === 0 && <Card className="text-center"><h2 className="font-semibold">No applicants yet</h2><p className="mt-1 text-muted">{jobId || status ? 'No applicants match these filters.' : 'When a worker replies 1 to your job SMS, they appear here.'}</p></Card>}
      <div className="space-y-4">{data?.map((a) => <ApplicantCard key={a.id} a={a} />)}</div>
    </div>
  )
}
