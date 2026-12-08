import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { AdminOnly } from '@/components/admin-only'
import { Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Select } from '@/components/ui/select'
import { ApiError } from '@/lib/api'
import { adminPost, fetchEmployers, type AdminEmployer } from '@/lib/admin'
import { shortDate } from '@/lib/complaints'

const TONE = { pending: 'bg-warn-soft text-warn', verified: 'bg-accent-soft text-accent', suspended: 'bg-danger-soft text-danger' }

function Row({ e, onDone }: { e: AdminEmployer; onDone: (text: string) => void }) {
  const qc = useQueryClient()
  const done = (text: string) => { onDone(`${e.business_name}: ${text}`); qc.invalidateQueries({ queryKey: ['admin-employers'] }); qc.invalidateQueries({ queryKey: ['metrics'] }) }
  const verify = useMutation({ mutationFn: () => adminPost<{ jobs_reopened: number }>(`/employers/${e.id}/verify`), onSuccess: (r) => done(r.jobs_reopened ? `Verified. ${r.jobs_reopened} job(s) reopened.` : 'Verified.') })
  const suspend = useMutation({ mutationFn: () => adminPost(`/employers/${e.id}/suspend`), onSuccess: () => done('Suspended. Their open jobs are closed.') })
  const err = verify.error ?? suspend.error
  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">{e.business_name}</h2>
          <p className="text-sm text-muted">{e.contact_name} · {e.email} · {e.phone}</p>
        </div>
        <span className={`rounded-full px-3 py-0.5 text-sm font-semibold ${TONE[e.verification]}`}>{e.verification}</span>
      </div>
      <p className="mt-2 text-sm">Udyam/GST: {e.udyam_or_gst ?? <span className="text-muted">not given</span>} · Trust {e.trust_score}/100 · {e.open_jobs} open job(s) · {e.open_complaints} open complaint(s) · joined {shortDate(e.created_at)}</p>
      {err && <p role="alert" className="mt-2 text-sm text-danger">{err instanceof ApiError ? err.message : 'Something went wrong.'}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        {e.verification !== 'verified' && <Button onClick={() => verify.mutate()} disabled={verify.isPending}>{e.verification === 'suspended' ? 'Restore (mark verified)' : 'Mark verified'}</Button>}
        {e.verification !== 'suspended' && <Button variant="outline" onClick={() => suspend.mutate()} disabled={suspend.isPending}>Suspend</Button>}
      </div>
    </Card>
  )
}

export default function AdminEmployers() {
  const [v, setV] = useState('pending')
  // Page-level, because a verified employer leaves the "waiting" list and would take a row-level message with it
  const [notice, setNotice] = useState('')
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['admin-employers', v], queryFn: () => fetchEmployers(v) })
  return (
    <AdminOnly>
      <div className="max-w-3xl">
        <h1 className="text-2xl font-bold">Employers</h1>
        <p className="mb-4 text-muted">Verify businesses (check the Udyam or GST number). Verified employers get +20 trust and a lighter listing check.</p>
        <div className="mb-4 max-w-xs"><Field id="ev" label="Show"><Select id="ev" value={v} onChange={(e) => { setV(e.target.value); setNotice('') }}>
          <option value="pending">Waiting for verification</option><option value="verified">Verified</option><option value="suspended">Suspended</option><option value="">All</option></Select></Field></div>
        {notice && <p role="status" className="mb-4 rounded-lg bg-accent-soft p-3 text-sm text-accent">{notice}</p>}
        {isPending && <p className="text-muted" role="status">Loading employers…</p>}
        {isError && <Card className="border-danger/30 bg-danger-soft"><p role="alert" className="text-danger">Could not load employers.</p><Button variant="outline" className="mt-3" onClick={() => refetch()}>Try again</Button></Card>}
        {data?.length === 0 && <Card className="text-center"><p className="text-muted">No employers in this list.</p></Card>}
        <div className="space-y-3">{data?.map((e) => <Row key={e.id} e={e} onDone={setNotice} />)}</div>
      </div>
    </AdminOnly>
  )
}
