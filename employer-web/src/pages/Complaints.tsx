import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Textarea } from '@/components/ui/textarea'
import { api, ApiError } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { fetchComplaints, KIND_LABEL, shortDate, STATUS_TONE, type Complaint } from '@/lib/complaints'

function ComplaintCard({ c }: { c: Complaint }) {
  const qc = useQueryClient()
  const [text, setText] = useState('')
  const reply = useMutation({
    mutationFn: () => api<Complaint>(`/complaints/${c.id}/reply`, { method: 'POST', json: { reply: text } }),
    onSuccess: () => { setText(''); qc.invalidateQueries({ queryKey: ['complaints'] }) },
  })
  const s = STATUS_TONE[c.status]
  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-semibold">{KIND_LABEL[c.kind]}</h2>
        <span className={`rounded-full px-3 py-0.5 text-sm font-semibold ${s.tone}`}>{s.label}</span>
      </div>
      <p className="mt-1 text-sm text-muted">{c.job_title} (Job {c.job_code}) · {shortDate(c.created_at)}</p>
      <p className="mt-3 rounded-lg bg-background p-3 text-sm">{c.note ?? 'The worker did not add details.'}</p>
      <p className="mt-2 text-xs text-muted">The worker's name is not shared with employers.</p>
      {c.employer_reply && <div className="mt-3 border-l-4 border-accent pl-3"><p className="text-sm font-semibold">Your reply</p><p className="text-sm">{c.employer_reply}</p></div>}
      {c.status === 'open' && (
        <form noValidate className="mt-4 space-y-2" onSubmit={(e) => { e.preventDefault(); reply.mutate() }}>
          <Field id={`reply-${c.id}`} label={c.employer_reply ? 'Update your reply' : 'Reply'} hint="A Kaam Line admin reads your reply.">
            <Textarea id={`reply-${c.id}`} className="min-h-20" maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} />
          </Field>
          {reply.isError && <p role="alert" className="text-sm text-danger">{reply.error instanceof ApiError ? reply.error.message : 'Something went wrong.'}</p>}
          <Button type="submit" disabled={reply.isPending || text.trim().length < 2}>{reply.isPending ? 'Sending…' : 'Send reply'}</Button>
        </form>
      )}
    </Card>
  )
}

export default function Complaints() {
  const { employer } = useAuth()
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['complaints'], queryFn: fetchComplaints })
  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold">Complaints</h1>
      <p className="mb-4 text-muted">What workers reported about your jobs. Open complaints lower your trust score until an admin resolves them.</p>
      {employer?.verification === 'suspended' && (
        <Card className="mb-4 border-danger/30 bg-danger-soft"><p role="status" className="font-semibold text-danger">Your account is suspended</p>
          <p className="mt-1 text-sm">Workers from two different jobs reported money problems. Your jobs are closed. Reply to the complaints below; an admin will review your account.</p></Card>
      )}
      {isPending && <p className="text-muted" role="status">Loading complaints…</p>}
      {isError && <Card className="border-danger/30 bg-danger-soft"><p role="alert" className="text-danger">Could not load complaints.</p><Button variant="outline" className="mt-3" onClick={() => refetch()}>Try again</Button></Card>}
      {data?.length === 0 && <Card className="text-center"><h2 className="font-semibold">No complaints</h2><p className="mt-1 text-muted">Nothing has been reported about your jobs.</p></Card>}
      <div className="space-y-4">{data?.map((c) => <ComplaintCard key={c.id} c={c} />)}</div>
    </div>
  )
}
