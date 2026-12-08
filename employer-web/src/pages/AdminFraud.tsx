import { useQuery } from '@tanstack/react-query'
import { AdminOnly } from '@/components/admin-only'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { fetchFraud } from '@/lib/admin'
import { shortDate } from '@/lib/complaints'

export default function AdminFraud() {
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['fraud'], queryFn: fetchFraud })
  return (
    <AdminOnly>
      <div className="max-w-3xl">
        <h1 className="text-2xl font-bold">Fraud reports</h1>
        <p className="mb-4 text-muted">Numbers that workers reported for pretending to be Kaam Line or asking for money (they reply 0).</p>
        {isPending && <p className="text-muted" role="status">Loading reports…</p>}
        {isError && <Card className="border-danger/30 bg-danger-soft"><p role="alert" className="text-danger">Could not load fraud reports.</p><Button variant="outline" className="mt-3" onClick={() => refetch()}>Try again</Button></Card>}
        {data?.length === 0 && <Card className="text-center"><h2 className="font-semibold">No reports yet</h2><p className="mt-1 text-muted">When a worker reports a scam call or SMS, it appears here.</p></Card>}
        <ul className="space-y-3">
          {data?.map((f) => (
            <li key={f.id}><Card>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-semibold tabular-nums">{f.suspect_number}</h2>
                {f.reports_for_number > 1 && <span className="rounded-full bg-danger-soft px-3 py-0.5 text-sm font-semibold text-danger">Reported by {f.reports_for_number} workers</span>}
              </div>
              <p className="mt-1 text-sm text-muted">Reported by {f.reported_by} · {shortDate(f.created_at)}</p>
              {f.note && <p className="mt-2 rounded-lg bg-background p-2.5 text-sm">{f.note}</p>}
            </Card></li>
          ))}
        </ul>
      </div>
    </AdminOnly>
  )
}
