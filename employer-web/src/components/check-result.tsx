import { CheckCircle2, Clock, XCircle } from 'lucide-react'
import { useI18n } from '@/lib/i18n'
import type { Job } from '@/lib/jobs'

/** Result of the listing check, in plain words. Outline in the result's colour, no fill. */
export function CheckResult({ job }: { job: Job }) {
  const { t, reason } = useI18n()
  if (job.status === 'draft') return null
  const view = {
    published: { Icon: CheckCircle2, tone: 'border-accent/50', text: 'text-accent', title: t('crPublished'), body: t('crPublishedBody') },
    in_review: { Icon: Clock, tone: 'border-warn/50', text: 'text-warn', title: t('crReview'), body: t('crReviewBody') },
    rejected: { Icon: XCircle, tone: 'border-danger/60', text: 'text-danger', title: t('crRejected'), body: t('crRejectedBody') },
    closed: { Icon: CheckCircle2, tone: 'border-accent/20', text: 'text-muted', title: t('crClosed'), body: t('crClosedBody') },
  }[job.status]
  return (
    <section className={`rounded-card border-2 p-5 sm:p-6 ${view.tone}`} role="status" aria-label={t('checkResult')} data-testid="check-result">
      <h2 className={`flex items-center gap-2 text-xl font-semibold ${view.text}`}><view.Icon size={22} aria-hidden /> {view.title}</h2>
      <p className="mt-1 text-foreground">{view.body}</p>
      {job.risk_reasons.length > 0 && (
        <>
          <p className="mt-4 text-sm font-semibold">{job.status === 'published' ? t('crNotes') : t('crWhy')}</p>
          <ul className="mt-1 space-y-1 text-sm">
            {job.risk_reasons.map((r) => <li key={r} className="flex gap-2"><span className={`mt-2 size-1.5 shrink-0 rounded-full bg-current ${view.text}`} aria-hidden />{reason(r)}</li>)}
          </ul>
        </>
      )}
      {job.status === 'published' && <p className="mt-4 text-sm">{t('crAlerted')} <strong className="font-display text-xl text-accent">{job.alerts_sent}</strong></p>}
    </section>
  )
}
