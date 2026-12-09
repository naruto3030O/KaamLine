import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { CheckResult } from '@/components/check-result'
import { Funnel } from '@/components/funnel'
import { PinMap } from '@/components/pin-map'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { api, ApiError } from '@/lib/api'
import { useErrorText, useI18n, type MsgKey } from '@/lib/i18n'
import { fetchJob, STATUS_LABEL, type Job, type SubmitResult } from '@/lib/jobs'

export default function JobDetail() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const { t } = useI18n()
  const errorText = useErrorText()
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

  if (isPending) return <p className="text-muted" role="status">{t('loadingJob')}</p>
  if (error || !j) {
    const notFound = error instanceof ApiError && error.status === 404
    return (
      <Card><p role="alert">{notFound ? t('jobNotFound') : t('jobLoadError')}</p>
        <Button asChild variant="outline" className="mt-3"><Link to="/jobs">{t('backToJobs')}</Link></Button></Card>
    )
  }
  const s = STATUS_LABEL[j.status]
  const rows: [string, string][] = [
    [t('typeOfWork'), t(`cat.${j.category}` as MsgKey)], [t('rowWorkers'), String(j.openings)],
    [t('rowWage'), t('rowWageValue', { wage: j.daily_wage, cycle: t(`pay.${j.pay_cycle}` as MsgKey).toLowerCase() })],
    [t('rowHours'), t('rowHoursValue', { h: j.hours_per_day, d: j.days_per_week })],
    [t('rowDates'), j.end_date ? t('rowDatesTo', { start: j.start_date, end: j.end_date }) : t('rowNoEnd', { start: j.start_date })],
    [t('rowBenefits'), j.benefits.length ? j.benefits.map((b) => t(`ben.${b}` as MsgKey)).join(', ') : t('none')],
    [t('rowLocation'), `${j.village}, ${j.district} (${j.pincode})`],
  ]
  return (
    <div className="max-w-2xl space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-bold">{j.title}</h1>
        <span className={`rounded-full px-3 py-0.5 text-sm font-semibold ${s.tone}`}>{t(`job.${j.status}` as MsgKey)}</span>
      </div>
      {j.status === 'draft' && (
        <Card className="bg-accent-soft">
          <p>{t('draftNote')}</p>
          {submit.isError && <p role="alert" className="mt-2 text-sm text-danger">{errorText(submit.error)}</p>}
          <Button className="mt-3" onClick={() => submit.mutate()} disabled={submit.isPending}>{submit.isPending ? t('checking') : t('checkPublish')}</Button>
        </Card>
      )}
      <CheckResult job={j} />
      {j.status === 'published' && (
        <Card>
          <h2 className="font-semibold">{t('closeTitle')}</h2>
          <p className="mt-1 text-sm text-muted">{t('closeBody')}</p>
          {close.isError && <p role="alert" className="mt-2 text-sm text-danger">{errorText(close.error)}</p>}
          {confirmClose ? (
            <div className="mt-3 flex flex-wrap gap-2">
              <Button onClick={() => close.mutate()} disabled={close.isPending}>{close.isPending ? t('closing') : t('closeConfirm')}</Button>
              <Button variant="outline" onClick={() => setConfirmClose(false)}>{t('cancel')}</Button>
            </div>
          ) : <Button variant="outline" className="mt-3" onClick={() => setConfirmClose(true)}>{t('closeJob')}</Button>}
        </Card>
      )}
      {j.status === 'published' && <Card><h2 className="font-semibold">{t('hiringFunnel')}</h2><Funnel funnel={j.funnel} /><Button asChild variant="outline" className="mt-3"><Link to="/applicants">{t('seeApplicants')}</Link></Button></Card>}
      <Card>
        <dl className="grid gap-x-4 gap-y-2 sm:grid-cols-[10rem_1fr]">
          {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-sm text-muted">{k}</dt><dd>{v}</dd></div>))}
        </dl>
        <p className="mt-4 whitespace-pre-wrap border-t border-border pt-3">{j.description}</p>
      </Card>
      {j.status !== 'rejected' && (
        <Card>
          <h2 className="font-semibold">{t('smsWithCode', { code: j.job_code })}</h2>
          <p className="mt-2 rounded-lg bg-background p-3 font-mono text-sm leading-relaxed" data-testid="sms-preview" lang="en">{j.sms_preview}</p>
        </Card>
      )}
      <PinMap lat={j.lat} lng={j.lng} label={`${j.village}, ${j.district}`} />
      <Button asChild variant="outline"><Link to="/jobs">{t('backToJobs')}</Link></Button>
    </div>
  )
}
