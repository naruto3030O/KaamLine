import { CheckCircle2, Clock, XCircle } from 'lucide-react'
import { Card } from '@/components/ui/card'
import type { Job } from '@/lib/jobs'

/** Result of the listing check, in plain words. */
export function CheckResult({ job }: { job: Job }) {
  if (job.status === 'draft') return null
  const view = {
    published: { Icon: CheckCircle2, tone: 'border-accent/40 bg-accent-soft', title: 'Published', body: 'Your job passed the check.' },
    in_review: { Icon: Clock, tone: 'border-warn/30 bg-warn-soft', title: 'Under review', body: 'A Kaam Line admin will look at this job before workers see it. The result will appear here.' },
    rejected: { Icon: XCircle, tone: 'border-danger/30 bg-danger-soft', title: 'Rejected', body: 'This job cannot be published. To post it, fix the problems below and create a new job.' },
    closed: { Icon: CheckCircle2, tone: 'border-border bg-surface', title: 'Closed', body: 'This job is closed.' },
  }[job.status]
  return (
    <Card className={view.tone} role="status" aria-label="Check result">
      <h2 className="flex items-center gap-2 text-lg font-bold"><view.Icon size={20} aria-hidden /> {view.title}</h2>
      <p className="mt-1">{view.body}</p>
      {job.risk_reasons.length > 0 && (
        <>
          <p className="mt-3 text-sm font-semibold">{job.status === 'published' ? 'Notes from the check' : 'Why'}</p>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">{job.risk_reasons.map((r) => <li key={r}>{r}</li>)}</ul>
        </>
      )}
      {job.status === 'published' && <p className="mt-3 text-sm">Workers alerted: <strong>{job.alerts_sent}</strong></p>}
      <p className="mt-3 text-xs text-muted">Risk score {job.risk_score} out of 100</p>
    </Card>
  )
}
