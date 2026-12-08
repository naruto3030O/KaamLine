import { useQuery } from '@tanstack/react-query'
import { Info } from 'lucide-react'
import { AdminOnly } from '@/components/admin-only'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { fetchMetrics, type Metric, type Metrics } from '@/lib/admin'

/** A headline number. When there is not enough data it says so instead of showing an invented zero. */
function StatTile({ label, metric, unit }: { label: string; metric: Metric; unit: string }) {
  return (
    <Card>
      <p className="text-sm text-muted">{label}</p>
      {metric.value === null
        ? <p className="mt-2 text-lg font-semibold text-muted">Not enough data yet</p>
        : <p className="mt-1 text-4xl font-bold tabular-nums">{metric.value}<span className="ml-1 text-base font-normal text-muted">{unit}</span></p>}
      <p className="mt-2 text-xs text-muted">{metric.note.replace(/^Not enough data yet: /, '')}</p>
    </Card>
  )
}

/** One series, three categories: a thin horizontal bar list with direct value labels (no legend needed). */
function DecisionBars({ d }: { d: Metrics['listing_check_decisions'] }) {
  const rows = [['Published straight away', d.publish], ['Sent to admin review', d.review], ['Blocked', d.reject]] as const
  const max = Math.max(1, ...rows.map(([, n]) => n))
  const total = rows.reduce((s, [, n]) => s + n, 0)
  return (
    <figure>
      <figcaption className="font-semibold">Listing check decisions</figcaption>
      <p className="text-sm text-muted">Jobs the listing check has decided on its own so far ({total}).</p>
      {total === 0 && <p className="mt-3 text-sm text-muted">No jobs have been checked yet.</p>}
      {total > 0 && <ul className="mt-4 space-y-3">
        {rows.map(([label, n]) => (
          <li key={label} className="grid grid-cols-[9rem_1fr_2.5rem] items-center gap-3 text-sm sm:grid-cols-[12rem_1fr_3rem]">
            <span>{label}</span>
            <span className="group relative block h-3" tabIndex={0} aria-label={`${label}: ${n}`}>
              <span className="absolute inset-y-0 left-0 rounded-r bg-chart" style={{ width: `${(n / max) * 100}%`, minWidth: n ? 4 : 0 }} />
              <span role="tooltip" className="pointer-events-none absolute -top-8 left-0 hidden whitespace-nowrap rounded bg-foreground px-2 py-1 text-xs text-white group-hover:block group-focus:block">
                {label}: {n} ({total ? Math.round((100 * n) / total) : 0}%)
              </span>
            </span>
            <span className="text-right font-semibold tabular-nums">{n}</span>
          </li>
        ))}
      </ul>}
    </figure>
  )
}

const COUNT_LABELS: [keyof Metrics['counts'], string][] = [
  ['workers_active', 'Active workers'], ['employers', 'Employers'], ['employers_pending', 'Waiting for verification'],
  ['employers_suspended', 'Suspended employers'], ['jobs_open', 'Open jobs'], ['jobs_in_review', 'Jobs under review'],
  ['alerts_sent', 'Job SMS alerts sent'], ['applications', 'Applications (consent given)'], ['hires', 'Hires'],
  ['complaints_open', 'Open complaints'], ['fraud_reports', 'Fraud reports'],
]

export default function AdminMetrics() {
  const { data, isPending, isError, refetch, dataUpdatedAt } = useQuery({ queryKey: ['metrics'], queryFn: fetchMetrics, refetchInterval: 15_000 })
  return (
    <AdminOnly>
      <div className="max-w-5xl space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Impact</h1>
          <p className="text-muted">Straight from the database, refreshed every 15 seconds.{dataUpdatedAt ? ` Last updated ${new Date(dataUpdatedAt).toLocaleTimeString('en-IN')}.` : ''}</p>
        </div>
        {isPending && <p className="text-muted" role="status">Loading metrics…</p>}
        {isError && <Card className="border-danger/30 bg-danger-soft"><p role="alert" className="text-danger">Could not load metrics.</p><Button variant="outline" className="mt-3" onClick={() => refetch()}>Try again</Button></Card>}
        {data && (
          <>
            {data.demo_data && (
              <p role="note" className="flex items-start gap-2 rounded-lg border border-warn/30 bg-warn-soft p-3 text-sm text-warn">
                <Info size={18} className="mt-0.5 shrink-0" aria-hidden /> <span><strong>Includes demo data.</strong> These numbers include invented demo employers, workers and jobs. They are not real results.</span>
              </p>
            )}
            <section aria-label="Headline metrics" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <StatTile label="Median days from publish to hire" metric={data.headline.median_days_to_hire} unit="days" />
              <StatTile label="Still working after 3 months" metric={data.headline.retention_3_months_pct} unit="%" />
              <StatTile label="Fake listings blocked" metric={data.headline.fake_listings_blocked} unit="jobs" />
              <StatTile label="Follow-ups reporting full pay" metric={data.headline.full_pay_pct} unit="%" />
            </section>
            <div className="grid gap-4 lg:grid-cols-2">
              <Card><DecisionBars d={data.listing_check_decisions} /></Card>
              <Card>
                <h2 className="font-semibold">Activity so far</h2>
                <dl className="mt-3 grid grid-cols-[1fr_auto] gap-x-4 gap-y-1.5 text-sm">
                  {COUNT_LABELS.map(([k, label]) => <div key={k} className="contents"><dt className="text-muted">{label}</dt><dd className="text-right font-semibold tabular-nums">{data.counts[k]}</dd></div>)}
                </dl>
              </Card>
            </div>
          </>
        )}
      </div>
    </AdminOnly>
  )
}
