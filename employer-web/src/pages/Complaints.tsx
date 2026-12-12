import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { EmptyState, ErrorState } from '@/components/states'
import { Textarea } from '@/components/ui/textarea'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { fetchComplaints, shortDate, STATUS_TONE, type Complaint } from '@/lib/complaints'
import { ListSkeleton } from '@/components/loading'
import { useErrorText, useI18n, type MsgKey } from '@/lib/i18n'

function ComplaintCard({ c }: { c: Complaint }) {
  const qc = useQueryClient()
  const { t } = useI18n()
  const errorText = useErrorText()
  const [text, setText] = useState('')
  const reply = useMutation({
    mutationFn: () => api<Complaint>(`/complaints/${c.id}/reply`, { method: 'POST', json: { reply: text } }),
    onSuccess: () => { setText(''); qc.invalidateQueries({ queryKey: ['complaints'] }) },
  })
  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="text-lg font-semibold text-accent">{t(`kind.${c.kind}` as MsgKey)}</h2>
        <span className={`pill ${STATUS_TONE[c.status].tone}`}>{t(`cst.${c.status}` as MsgKey)}</span>
      </div>
      <p className="mt-1 text-sm text-muted">{c.job_title} ({t('jobCode', { code: c.job_code })}) · {shortDate(c.created_at)}</p>
      <p className="mt-3 border-l-2 border-coral pl-3">{c.note ?? t('noDetails')}</p>
      <p className="mt-2 text-xs text-muted">{t('nameHidden')}</p>
      {c.employer_reply && <div className="mt-3 border-l-4 border-accent pl-3"><p className="text-sm font-semibold">{t('yourReply')}</p><p className="text-sm">{c.employer_reply}</p></div>}
      {c.status === 'open' && (
        <form noValidate className="mt-4 space-y-2" onSubmit={(e) => { e.preventDefault(); reply.mutate() }}>
          <Field id={`reply-${c.id}`} label={c.employer_reply ? t('updateReply') : t('reply')} hint={t('replyHint')}>
            <Textarea id={`reply-${c.id}`} className="min-h-20" maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} />
          </Field>
          {reply.isError && <p role="alert" className="text-sm text-danger">{errorText(reply.error)}</p>}
          <Button type="submit" disabled={reply.isPending || text.trim().length < 2}>{reply.isPending ? t('sending') : t('sendReply')}</Button>
        </form>
      )}
    </Card>
  )
}

export default function Complaints() {
  const { employer } = useAuth()
  const { t } = useI18n()
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['complaints'], queryFn: fetchComplaints })
  return (
    <div className="max-w-3xl">
      <h1 className="page-title">{t('complaintsTitle')}</h1>
      <p className="mb-8 mt-2 text-muted">{t('complaintsSub')}</p>
      {employer?.verification === 'suspended' && (
        <Card className="mb-6 border-2 border-danger/50"><p role="status" className="font-semibold text-danger">{t('suspendedTitle')}</p>
          <p className="mt-1 text-sm">{t('suspendedBody')}</p></Card>
      )}
      {isPending && <ListSkeleton rows={2} label={t('loadingComplaints')} />}
      {isError && <ErrorState text={t('complaintsError')} onRetry={() => refetch()} />}
      {data?.length === 0 && <EmptyState title={t('noComplaints')} body={t('noComplaintsBody')} />}
      <div className="space-y-4">{data?.map((c) => <ComplaintCard key={c.id} c={c} />)}</div>
    </div>
  )
}
