import { CheckCircle2, Clock, XCircle } from 'lucide-react'
import { Card } from '@/components/ui/card'
import { useI18n } from '@/lib/i18n'
import type { Job } from '@/lib/jobs'

/** Result of the listing check, in plain words. */
export function CheckResult({ job }: { job: Job }) {
  const { t, reason } = useI18n()
  if (job.status === 'draft') return null
  const view = {
    published: { Icon: CheckCircle2, tone: 'border-accent/40 bg-accent-soft', title: t('crPublished'), body: t('crPublishedBody') },
    in_review: { Icon: Clock, tone: 'border-warn/30 bg-warn-soft', title: t('crReview'), body: t('crReviewBody') },
    rejected: { Icon: XCircle, tone: 'border-danger/30 bg-danger-soft', title: t('crRejected'), body: t('crRejectedBody') },
    closed: { Icon: CheckCircle2, tone: 'border-border bg-surface', title: t('crClosed'), body: t('crClosedBody') },
  }[job.status]
  return (
    <Card className={view.tone} role="status" aria-label={t('checkResult')} data-testid="check-result">
      <h2 className="flex items-center gap-2 text-lg font-bold"><view.Icon size={20} aria-hidden /> {view.title}</h2>
      <p className="mt-1">{view.body}</p>
      {job.risk_reasons.length > 0 && (
        <>
          <p className="mt-3 text-sm font-semibold">{job.status === 'published' ? t('crNotes') : t('crWhy')}</p>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">{job.risk_reasons.map((r) => <li key={r}>{reason(r)}</li>)}</ul>
        </>
      )}
      {job.status === 'published' && <p className="mt-3 text-sm">{t('crAlerted')} <strong>{job.alerts_sent}</strong></p>}
      <p className="mt-3 text-xs text-muted">{t('crRisk', { n: job.risk_score })}</p>
    </Card>
  )
}
