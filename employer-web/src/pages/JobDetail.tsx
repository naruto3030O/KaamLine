import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { CheckResult } from '@/components/check-result'
import { Funnel } from '@/components/funnel'
import { PinMap } from '@/components/pin-map'
import { SmsBubble } from '@/components/sms-bubble'
import { ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { api, ApiError } from '@/lib/api'
import { useErrorText, useI18n, type MsgKey } from '@/lib/i18n'
import { DetailSkeleton } from '@/components/loading'
import { fetchJob, STATUS_LABEL, type Job, type SubmitResult } from '@/lib/jobs'

export default function JobDetail() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const { t } = useI18n()
  const errorText = useErrorText()
  // Opened from My jobs: show the row we already have at once, and refresh it in the background.
  const { data: j, isPending, error, refetch } = useQuery({
    queryKey: ['jobs', id], queryFn: () => fetchJob(id), retry: false,
    placeholderData: () => qc.getQueryData<Job[]>(['jobs'])?.find((x) => String(x.id) === String(id)),
  })
  const [confirmClose, setConfirmClose] = useState(false)
  const close = useMutation({
    mutationFn: () => api<Job & { applicants_notified: number }>(`/jobs/${id}/close`, { method: 'POST' }),
    onSuccess: (res) => { setConfirmClose(false); qc.setQueryData(['jobs', id], res); qc.invalidateQueries({ queryKey: ['jobs'] }); qc.invalidateQueries({ queryKey: ['applications'] }) },
  })
  const submit = useMutation({
    mutationFn: () => api<SubmitResult>(`/jobs/${id}/submit`, { method: 'POST' }),
    onSuccess: (res) => { qc.setQueryData(['jobs', id], res.job); qc.invalidateQueries({ queryKey: ['jobs'] }) },
  })

  const back = <Link to="/jobs" className="inline-flex min-h-11 items-center gap-2 text-sm text-accent hover:underline"><ArrowLeft size={16} aria-hidden /> {t('backToJobs')}</Link>
  if (isPending) return <DetailSkeleton label={t('loadingJob')} />
  if (error || !j) {
    const notFound = error instanceof ApiError && error.status === 404
    return <div className="space-y-4">{back}<ErrorState text={notFound ? t('jobNotFound') : t('jobLoadError')} onRetry={() => refetch()} /></div>
  }
  const s = STATUS_LABEL[j.status]
  const rows: [string, string][] = [
    [t('typeOfWork'), t(`cat.${j.category}` as MsgKey)], [t('rowWorkers'), String(j.openings)],
    j.pay_unit === 'month' && j.monthly_salary
      ? [t('rowPay'), t('rowPayMonth', { salary: j.monthly_salary, day: j.daily_wage })]
      : [t('rowWage'), t('rowWageValue', { wage: j.daily_wage, cycle: t(`pay.${j.pay_cycle}` as MsgKey).toLowerCase() })],
    [t('rowLength'), t(`len.${j.job_length}` as MsgKey)],
    ...(j.payment_method ? [[t('rowPayment'), t(`pm.${j.payment_method}` as MsgKey)] as [string, string]] : []),
    ...(j.training_given || j.pf_esi ? [[t('rowExtras'), [j.training_given && t('trainingGiven'), j.pf_esi && t('pfEsi')].filter(Boolean).join(', ')] as [string, string]] : []),
    [t('rowHours'), t('rowHoursValue', { h: j.hours_per_day, d: j.days_per_week })],
    [t('rowDates'), j.end_date ? t('rowDatesTo', { start: j.start_date, end: j.end_date })
      : j.job_length === 'long_term' ? t('rowFrom', { start: j.start_date }) : t('rowNoEnd', { start: j.start_date })],
    [t('rowBenefits'), j.benefits.length ? j.benefits.map((b) => t(`ben.${b}` as MsgKey)).join(', ') : t('none')],
    ...(j.apply_by ? [[t('rowApplyBy'), j.apply_by] as [string, string]] : []),
    [t('rowLocation'), `${j.place}, ${j.district}, ${j.state} (${j.pincode})`],
  ]
  return (
    <div className="space-y-8">
      <div>
        {back}
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
          <h1 className="page-title">{j.title}</h1>
          <span className={`pill ${s.tone}`}>{t(`job.${j.status}` as MsgKey)}</span>
          {j.status === 'published' && !j.applications_open && <span className="pill text-muted">{t('pillApplyClosed')}</span>}
        </div>
        <p className="mt-1 text-muted">{t('jobCode', { code: j.job_code })}</p>
        {j.status === 'published' && j.apply_by && (
          <p className="mt-3 max-w-2xl border-l-2 border-coral pl-3 text-sm text-muted">
            {j.applications_open ? t('applyOpenUntil', { date: j.apply_by }) : t('applyClosed', { date: j.apply_by })}
          </p>
        )}
      </div>

      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-6">
          {j.status === 'draft' && (
            <section className="rounded-card border-2 border-dashed border-accent/40 p-5 sm:p-6">
              <p>{t('draftNote')}</p>
              {submit.isError && <p role="alert" className="mt-2 text-sm font-medium text-danger">{errorText(submit.error)}</p>}
              <Button className="mt-4 min-h-12 px-7" onClick={() => submit.mutate()} disabled={submit.isPending}>{submit.isPending ? t('checking') : t('checkPublish')}</Button>
            </section>
          )}
          <CheckResult job={j} />
          {j.status === 'published' && (
            <Card>
              <h2 className="text-lg font-semibold text-accent">{t('hiringFunnel')}</h2>
              <Funnel funnel={j.funnel} />
              <Button asChild variant="outline" className="mt-4"><Link to="/applicants">{t('seeApplicants')}</Link></Button>
            </Card>
          )}
          <Card>
            <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-[10rem_1fr]">
              {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-sm text-muted">{k}</dt><dd>{v}</dd></div>))}
            </dl>
            <p className="mt-5 whitespace-pre-wrap border-t border-accent/15 pt-4 leading-relaxed">{j.description}</p>
          </Card>
        </div>

        <aside className="space-y-6">
          {j.status !== 'rejected' && (
            <section>
              <h2 className="mb-3 text-sm font-semibold text-accent">{t('smsWithCode', { code: j.job_code })}</h2>
              <SmsBubble text={j.sms_preview} />
            </section>
          )}
          <PinMap lat={j.lat} lng={j.lng} label={`${j.village}, ${j.district}`} />
          {j.status === 'published' && (
            <section className="border-t border-accent/20 pt-5">
              <h2 className="font-semibold text-accent">{t('closeTitle')}</h2>
              <p className="mt-1 text-sm text-muted">{t('closeBody')}</p>
              {close.isError && <p role="alert" className="mt-2 text-sm font-medium text-danger">{errorText(close.error)}</p>}
              {confirmClose ? (
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button onClick={() => close.mutate()} disabled={close.isPending}>{close.isPending ? t('closing') : t('closeConfirm')}</Button>
                  <Button variant="outline" onClick={() => setConfirmClose(false)}>{t('cancel')}</Button>
                </div>
              ) : <Button variant="outline" className="mt-3" onClick={() => setConfirmClose(true)}>{t('closeJob')}</Button>}
            </section>
          )}
        </aside>
      </div>
    </div>
  )
}
