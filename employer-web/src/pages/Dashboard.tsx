import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/lib/auth'
import { fetchApplicants } from '@/lib/applicants'
import { fetchComplaints } from '@/lib/complaints'
import { useI18n } from '@/lib/i18n'
import { fetchJobs } from '@/lib/jobs'

const TONE = { pending: 'bg-warn-soft text-warn', verified: 'bg-accent-soft text-accent', suspended: 'bg-danger-soft text-danger' } as const

export default function Dashboard() {
  const { employer } = useAuth()
  const { t } = useI18n()
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: fetchJobs, enabled: !!employer })
  const apps = useQuery({ queryKey: ['applications', '', ''], queryFn: () => fetchApplicants(), enabled: !!employer })
  const complaints = useQuery({ queryKey: ['complaints'], queryFn: fetchComplaints, enabled: !!employer })
  if (!employer) return null
  const openComplaints = complaints.data?.filter((c) => c.status === 'open').length
  const startOfToday = new Date().setHours(0, 0, 0, 0)
  const newApplicants = apps.data?.filter((a) => a.status === 'applied').length
  const screenings = apps.data?.filter((a) => a.status === 'screening' && a.screening_at && new Date(a.screening_at).getTime() >= startOfToday && new Date(a.screening_at).getTime() < startOfToday + 7 * 864e5).length
  const openJobs = jobs.data?.filter((j) => j.status === 'published').length
  const verification = {
    pending: [t('verPending'), t('verPendingBody')], verified: [t('verVerified'), t('verVerifiedBody')], suspended: [t('verSuspended'), t('verSuspendedBody')],
  }[employer.verification]

  // A dash means the number has not loaded yet. It is never an invented zero.
  const stats: { label: string; note: string; value?: number }[] = [
    { label: t('statOpenJobs'), note: t('statOpenJobsNote'), value: openJobs },
    { label: t('statNewApplicants'), note: t('statNewApplicantsNote'), value: newApplicants },
    { label: t('statScreenings'), note: t('statScreeningsNote'), value: screenings },
    { label: t('statComplaints'), note: t('statComplaintsNote'), value: openComplaints },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">{t('hello', { name: employer.contact_name })}</h1>
        <p className="text-muted">{employer.business_name}</p>
      </div>

      <section aria-label={t('summary')} data-testid="summary" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map((s) => (
          <Card key={s.label}>
            <p className="text-sm text-muted">{s.label}</p>
            <p className="mt-1 text-3xl font-bold" aria-label={s.value === undefined ? t('noDataYet') : undefined}>{s.value ?? '—'}</p>
            <p className="mt-1 text-xs text-muted">{s.note}</p>
          </Card>
        ))}
      </section>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h2 className="font-semibold">{t('trustTitle')}</h2>
          <p className="mt-1 text-4xl font-bold" data-testid="trust-score">{employer.trust_score}<span className="text-lg font-normal text-muted"> / 100</span></p>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-border" role="progressbar" aria-valuenow={employer.trust_score} aria-valuemin={0} aria-valuemax={100} aria-label={t('trustTitle')}>
            <div className="h-full bg-accent" style={{ width: `${employer.trust_score}%` }} />
          </div>
          <p className="mt-3 text-sm text-muted">{t('trustHelp')}</p>
        </Card>
        <Card>
          <h2 className="font-semibold">{t('verificationTitle')}</h2>
          <p className={`mt-2 inline-block rounded-full px-3 py-1 text-sm font-semibold ${TONE[employer.verification]}`}>{verification[0]}</p>
          <p className="mt-3 text-sm text-muted">{verification[1]}</p>
        </Card>
      </div>

      {jobs.data && jobs.data.length === 0 && <Card className="text-center">
        <h2 className="text-lg font-semibold">{t('noJobsTitle')}</h2>
        <p className="mx-auto mt-1 max-w-md text-muted">{t('noJobsBody')}</p>
        <Button asChild className="mt-4"><Link to="/jobs/new">{t('navPostJob')}</Link></Button>
      </Card>}
    </div>
  )
}
