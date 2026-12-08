import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import { PinMap } from '@/components/pin-map'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { ApiError } from '@/lib/api'
import { benefitLabel, categoryLabel, fetchJob, payCycleLabel, STATUS_LABEL } from '@/lib/jobs'

export default function JobDetail() {
  const { id = '' } = useParams()
  const { data: j, isPending, error } = useQuery({ queryKey: ['jobs', id], queryFn: () => fetchJob(id), retry: false })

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
        <p className="rounded-lg bg-accent-soft p-3 text-sm" role="status">Saved as a draft. Workers are not alerted yet. Checking and publishing arrives in the next milestone.</p>
      )}
      <Card>
        <dl className="grid gap-x-4 gap-y-2 sm:grid-cols-[10rem_1fr]">
          {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-sm text-muted">{k}</dt><dd>{v}</dd></div>))}
        </dl>
        <p className="mt-4 whitespace-pre-wrap border-t border-border pt-3">{j.description}</p>
      </Card>
      <Card>
        <h2 className="font-semibold">SMS workers will receive (job code {j.job_code})</h2>
        <p className="mt-2 rounded-lg bg-background p-3 font-mono text-sm leading-relaxed" data-testid="sms-preview">{j.sms_preview}</p>
      </Card>
      <PinMap lat={j.lat} lng={j.lng} label={`${j.village}, ${j.district}`} />
      <Button asChild variant="outline"><Link to="/jobs">Back to my jobs</Link></Button>
    </div>
  )
}
