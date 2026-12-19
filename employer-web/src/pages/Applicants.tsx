import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Lock, MapPin, Phone, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { EmptyState, ErrorState } from '@/components/states'
import { Input } from '@/components/ui/input'
import { DateInput } from '@/components/ui/date-input'
import { Select } from '@/components/ui/select'
import { api } from '@/lib/api'
import { APP_STATUS, fetchApplicants, formatIST, type Applicant, type AppStatus } from '@/lib/applicants'
import { useErrorText, useI18n, type MsgKey } from '@/lib/i18n'
import { ListSkeleton } from '@/components/loading'
import { fetchJobs } from '@/lib/jobs'

function ApplicantCard({ a }: { a: Applicant }) {
  const qc = useQueryClient()
  const { t } = useI18n()
  const errorText = useErrorText()
  const [panel, setPanel] = useState<'invite' | 'hire' | null>(null)
  const [when, setWhen] = useState('')
  const [place, setPlace] = useState(a.screening_place ?? '')
  const monthly = a.job_pay_unit === 'month'
  const [wage, setWage] = useState(String(monthly ? a.job_monthly_salary ?? '' : a.job_daily_wage))
  const refresh = () => { setPanel(null); qc.invalidateQueries({ queryKey: ['applications'] }); qc.invalidateQueries({ queryKey: ['jobs'] }) }
  const act = (path: string, json?: unknown) => () => api(`/applications/${a.id}/${path}`, { method: 'POST', json })
  // The field says India time, so send India time explicitly whatever the browser's time zone is
  const invite = useMutation({ mutationFn: () => act('screening', { screening_at: `${when}:00+05:30`, place })(), onSuccess: refresh })
  const hire = useMutation({ mutationFn: () => act('hire', monthly ? { agreed_monthly_salary: Number(wage) } : { agreed_daily_wage: Number(wage) })(), onSuccess: refresh })
  const reject = useMutation({ mutationFn: act('reject'), onSuccess: refresh })
  const end = useMutation({ mutationFn: (leftEarly: boolean) => act('end', { left_early: leftEarly })(), onSuccess: refresh })
  const error = [invite, hire, reject, end].map((m) => m.error).find(Boolean)
  const busy = invite.isPending || hire.isPending || reject.isPending || end.isPending
  const s = APP_STATUS[a.status as AppStatus]
  // "Now" in India time, as the value a datetime-local field expects
  const minWhen = new Date(Date.now() + 5.5 * 3600_000).toISOString().slice(0, 16)

  return (
    <Card data-testid="applicant">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-accent">{a.name ?? t('worker')}{a.iti_verified && <span className="pill ml-2 align-middle text-accent"><ShieldCheck size={12} aria-hidden /> {t('itiVerified')}</span>}</h2>
          <p className="mt-0.5 flex items-center gap-1 text-sm text-muted"><MapPin size={14} aria-hidden /> {a.village ?? t('noVillage')}{a.distance_km !== null && ` · ${t('kmAway', { km: a.distance_km })}`}</p>
        </div>
        <span className={`pill ${s.tone}`}>{t(`app.${a.status}` as MsgKey)}</span>
      </div>
      <p className="mt-2 text-sm text-muted">{t('forJob', { title: a.job_title, code: a.job_code })}</p>
      {a.skills.length > 0 && <ul className="mt-2 flex flex-wrap gap-1.5" aria-label={t('skills')}>{a.skills.map((k) => <li key={k} className="pill text-muted">{t(`cat.${k}` as MsgKey)}</li>)}</ul>}
      {a.why_matched && <p className="mt-3 border-l-2 border-coral pl-3 text-sm"><span className="font-semibold text-accent">{t('whyMatched')} </span><span lang="en">{a.why_matched}</span></p>}

      <p className="mt-3 flex items-center gap-2 text-sm" data-testid="phone-line">
        {a.phone ? <><Phone size={14} aria-hidden /> <a className="font-semibold text-accent underline" href={`tel:${a.phone}`}>{a.phone}</a></>
          : <><Lock size={14} aria-hidden /> <span className="text-muted">{t('phoneHidden')}</span></>}
      </p>
      {a.screening_at && <p className="mt-2 text-sm"><strong>{t('screeningLabel')}</strong> {t('screeningWhere', { when: formatIST(a.screening_at), place: a.screening_place ?? '' })}
        {a.status === 'screening' && <span className={`pill ml-2 ${a.screening_confirmed ? 'text-accent' : 'text-muted'}`}>{a.screening_confirmed ? t('willCome') : t('waitingReply')}</span>}</p>}
      {a.agreed_daily_wage && <p className="mt-2 text-sm"><strong>{t('agreedWage')}</strong> {a.agreed_monthly_salary
        ? t('agreedSalaryBody', { salary: a.agreed_monthly_salary }) : t('agreedWageBody', { wage: a.agreed_daily_wage })}</p>}

      {error && <p role="alert" className="mt-3 rounded-xl border border-danger/40 p-2.5 text-sm font-medium text-danger">{errorText(error)}</p>}

      {panel === 'invite' && (
        <form noValidate className="mt-4 space-y-3 rounded-2xl border border-dashed border-accent/40 p-4" onSubmit={(e) => { e.preventDefault(); invite.mutate() }}>
          <Field id={`when-${a.id}`} label={t('whenIndia')}><DateInput id={`when-${a.id}`} type="datetime-local" min={minWhen} required value={when} onChange={(e) => setWhen(e.target.value)} /></Field>
          <Field id={`place-${a.id}`} label={t('place')} hint={t('placeHint')}><Input id={`place-${a.id}`} required minLength={3} maxLength={200} value={place} onChange={(e) => setPlace(e.target.value)} /></Field>
          <p className="text-sm text-muted">{t('inviteNote')}</p>
          <div className="flex gap-2"><Button type="submit" disabled={busy}>{invite.isPending ? t('sending') : t('sendInvite')}</Button><Button type="button" variant="outline" onClick={() => setPanel(null)}>{t('cancel')}</Button></div>
        </form>
      )}
      {panel === 'hire' && (
        <form noValidate className="mt-4 space-y-3 rounded-2xl border border-dashed border-accent/40 p-4" onSubmit={(e) => { e.preventDefault(); hire.mutate() }}>
          <Field id={`wage-${a.id}`} label={monthly ? t('agreedMonthlySalary') : t('agreedDailyWage')}
            hint={monthly ? t('agreedSalaryHint', { salary: a.job_monthly_salary ?? '' }) : t('agreedWageHint', { wage: a.job_daily_wage })}>
            <Input id={`wage-${a.id}`} type="number" inputMode="numeric" min={monthly ? a.job_monthly_salary ?? 1 : a.job_daily_wage} required value={wage} onChange={(e) => setWage(e.target.value)} /></Field>
          <div className="flex gap-2"><Button type="submit" disabled={busy}>{hire.isPending ? t('hiring') : t('confirmHire')}</Button><Button type="button" variant="outline" onClick={() => setPanel(null)}>{t('cancel')}</Button></div>
        </form>
      )}

      {!panel && (
        <div className="mt-4 flex flex-wrap gap-2">
          {a.status === 'applied' && <Button onClick={() => setPanel('invite')} disabled={busy}>{t('actInvite')}</Button>}
          {a.status === 'screening' && <>
            <Button onClick={() => setPanel('hire')} disabled={busy}>{t('actHire')}</Button>
            <Button variant="outline" onClick={() => setPanel('invite')} disabled={busy}>{t('actReschedule')}</Button>
          </>}
          {(a.status === 'applied' || a.status === 'screening') && <Button variant="outline" onClick={() => reject.mutate()} disabled={busy}>{reject.isPending ? t('rejecting') : t('actReject')}</Button>}
          {a.status === 'hired' && <>
            <Button onClick={() => end.mutate(false)} disabled={busy}>{end.isPending ? t('saving') : t('actFinish')}</Button>
            <Button variant="outline" onClick={() => end.mutate(true)} disabled={busy}>{t('actLeftEarly')}</Button>
          </>}
        </div>
      )}
    </Card>
  )
}

export default function Applicants() {
  const { t } = useI18n()
  const [jobId, setJobId] = useState('')
  const [status, setStatus] = useState('')
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: fetchJobs })
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['applications', jobId, status], queryFn: () => fetchApplicants(jobId, status) })
  return (
    <div className="max-w-3xl">
      <h1 className="page-title">{t('applicantsTitle')}</h1>
      <p className="mb-8 mt-2 text-muted">{t('applicantsSub')}</p>
      <div className="mb-8 grid gap-4 sm:grid-cols-2">
        <Field id="f_job" label={t('fJob')}><Select id="f_job" value={jobId} onChange={(e) => setJobId(e.target.value)}>
          <option value="">{t('allJobs')}</option>{jobs.data?.filter((j) => j.status !== 'draft').map((j) => <option key={j.id} value={j.id}>{j.title} ({t('jobCode', { code: j.job_code })})</option>)}</Select></Field>
        <Field id="f_status" label={t('fStatus')}><Select id="f_status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">{t('all')}</option>{Object.keys(APP_STATUS).map((k) => <option key={k} value={k}>{t(`app.${k}` as MsgKey)}</option>)}</Select></Field>
      </div>
      {isPending && <ListSkeleton label={t('loadingApplicants')} />}
      {isError && <ErrorState text={t('applicantsError')} onRetry={() => refetch()} />}
      {data?.length === 0 && <EmptyState title={t('noApplicants')} body={jobId || status ? t('noApplicantsFiltered') : t('noApplicantsBody')} />}
      <div className="space-y-5">{data?.map((a) => <ApplicantCard key={a.id} a={a} />)}</div>
    </div>
  )
}
