import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import { AdminOnly } from '@/components/admin-only'
import { Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { adminPost, searchWorkers, type AdminWorker } from '@/lib/admin'
import { categoryLabel } from '@/lib/jobs'

function Row({ w, q }: { w: AdminWorker; q: string }) {
  const qc = useQueryClient()
  const toggle = useMutation({ mutationFn: () => adminPost(`/workers/${w.id}/iti-verify`, { verified: !w.iti_verified }), onSuccess: () => qc.invalidateQueries({ queryKey: ['admin-workers', q] }) })
  return (
    <Card className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 className="font-semibold">{w.name ?? 'Name not given'} {w.iti_verified && <span className="ml-1 inline-flex items-center gap-1 rounded-full bg-accent-soft px-2 py-0.5 align-middle text-xs font-semibold text-accent"><ShieldCheck size={12} aria-hidden /> ITI verified</span>}</h2>
        <p className="text-sm text-muted">{w.phone} · {w.village ?? 'no village'} · {w.skills.map(categoryLabel).join(', ') || 'no skills yet'} · {w.status}</p>
      </div>
      <Button variant={w.iti_verified ? 'outline' : 'default'} onClick={() => toggle.mutate()} disabled={toggle.isPending}>{w.iti_verified ? 'Remove ITI badge' : 'Mark ITI verified'}</Button>
    </Card>
  )
}

export default function AdminWorkers() {
  const [text, setText] = useState('')
  const [q, setQ] = useState('')
  useEffect(() => { const t = setTimeout(() => setQ(text.trim()), 300); return () => clearTimeout(t) }, [text])
  const { data, isFetching, isError } = useQuery({ queryKey: ['admin-workers', q], queryFn: () => searchWorkers(q), enabled: q.length >= 2 })
  return (
    <AdminOnly>
      <div className="max-w-3xl">
        <h1 className="text-2xl font-bold">Workers: ITI badge</h1>
        <p className="mb-4 text-muted">When an ITI partner has checked a worker's skills, mark them verified. Employers see the badge on applicants.</p>
        <div className="mb-4 max-w-md"><Field id="wq" label="Find a worker" hint="Type a name, or the last digits of the phone number."><Input id="wq" type="search" value={text} onChange={(e) => setText(e.target.value)} /></Field></div>
        {q.length >= 2 && isFetching && !data && <p className="text-muted" role="status">Searching…</p>}
        {isError && <p role="alert" className="text-danger">Search failed. Try again.</p>}
        {data?.length === 0 && <Card className="text-center"><p className="text-muted">No worker found for “{q}”.</p></Card>}
        <div className="space-y-3">{data?.map((w) => <Row key={w.id} w={w} q={q} />)}</div>
      </div>
    </AdminOnly>
  )
}
