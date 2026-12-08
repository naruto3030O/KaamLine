import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Funnel } from '@/components/funnel'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { categoryLabel, fetchJobs, STATUS_LABEL } from '@/lib/jobs'

export default function MyJobs() {
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['jobs'], queryFn: fetchJobs })
  return (
    <div>
      <div className="mb-4 flex items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">My jobs</h1>
        <Button asChild><Link to="/jobs/new">Post a job</Link></Button>
      </div>
      {isPending && <p className="text-muted" role="status">Loading your jobs…</p>}
      {isError && (
        <Card className="border-danger/30 bg-danger-soft"><p role="alert" className="text-danger">Could not load your jobs.</p>
          <Button variant="outline" className="mt-3" onClick={() => refetch()}>Try again</Button></Card>
      )}
      {data?.length === 0 && (
        <Card className="text-center"><h2 className="font-semibold">No jobs yet</h2>
          <p className="mt-1 text-muted">Your posted jobs will appear here.</p>
          <Button asChild className="mt-4"><Link to="/jobs/new">Post your first job</Link></Button></Card>
      )}
      <ul className="space-y-3">
        {data?.map((j) => {
          const s = STATUS_LABEL[j.status]
          return (
            <li key={j.id}>
              <Link to={`/jobs/${j.id}`} className="block rounded-card border border-border bg-surface p-4 hover:bg-accent-soft/40">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-semibold">{j.title}</h2>
                  <span className={`rounded-full px-3 py-0.5 text-xs font-semibold ${s.tone}`}>{s.label}</span>
                </div>
                <p className="mt-1 text-sm text-muted">{categoryLabel(j.category)} · ₹{j.daily_wage}/day · {j.village} · Job {j.job_code}</p>
                {(j.status === 'published' || j.status === 'closed') && <Funnel funnel={j.funnel} />}
              </Link>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
