import { useQuery } from '@tanstack/react-query'
import { BadgeCheck, Clock, Plus, ShieldAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/loading'
import { Card } from '@/components/ui/card'
import { POST_MIN_TRUST, useAuth } from '@/lib/auth'
import { fetchApplicants } from '@/lib/applicants'
import { fetchComplaints } from '@/lib/complaints'
import { useI18n } from '@/lib/i18n'
import { fetchJobs } from '@/lib/jobs'

const TONE = { pending: 'text-warn', verified: 'text-accent', suspended: 'text-danger' } as const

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
  const stats: { label: string; to: string; value?: number }[] = [
    { label: t('statOpenJobs'), to: '/jobs', value: openJobs },
    { label: t('statNewApplicants'), to: '/applicants', value: newApplicants },
    { label: t('statScreenings'), to: '/applicants', value: screenings },
    { label: t('statComplaints'), to: '/complaints', value: openComplaints },
  ]

  return (
    <div className="space-y-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="page-title">{t('hello', { name: employer.contact_name })}</h1>
          <p className="mt-1 text-muted">{employer.business_name}</p>
        </div>
        <Button asChild className="min-h-12 px-6"><Link to="/jobs/new"><Plus size={18} aria-hidden /> {t('navPostJob')}</Link></Button>
      </div>

      <section aria-label={t('summary')} data-testid="summary" className="grid grid-cols-2 border-y border-accent/20 lg:grid-cols-4">
        {stats.map((s, i) => (
          <Link key={s.label} to={s.to}
            className={`group px-1 py-6 sm:px-6 ${i % 2 ? 'border-l border-accent/20 pl-5' : ''} ${i === 2 ? 'border-t border-accent/20 lg:border-l lg:border-t-0 lg:pl-6' : ''} ${i === 3 ? 'border-t border-accent/20 lg:border-t-0' : ''}`}>
            <p className="font-display text-5xl font-bold leading-none text-accent" aria-label={s.value === undefined ? t('noDataYet') : undefined}>{s.value ?? <Skeleton className="h-12 w-12" />}</p>
            <p className="mt-2 text-sm text-muted group-hover:text-accent group-hover:underline">{s.label}</p>
          </Link>
        ))}
      </section>

      <div className="grid gap-5 md:grid-cols-2">
        <Card>
          <h2 className="text-lg font-semibold text-accent">{t('trustTitle')}</h2>
          <p className="mt-2 font-display text-5xl font-bold leading-none text-accent" data-testid="trust-score">{employer.trust_score}<span className="font-sans text-lg font-normal text-muted"> / 100</span></p>
          <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-accent/10" role="progressbar" aria-valuenow={employer.trust_score} aria-valuemin={0} aria-valuemax={100} aria-label={t('trustTitle')}>
            <div className="h-full rounded-full bg-accent" style={{ width: `${employer.trust_score}%` }} />
          </div>
          <p className="mt-3 text-sm text-muted">{t('trustHelpShort')} {t('trustRule')}</p>
          {employer.role !== 'admin' && employer.trust_score < POST_MIN_TRUST && (
            <p role="alert" className="mt-3 rounded-xl border border-danger/40 p-3 text-sm font-medium text-danger">
              {t('trustBlockedBody', { score: employer.trust_score })}
            </p>
          )}
        </Card>
        <Card>
          <h2 className="text-lg font-semibold text-accent">{t('verificationTitle')}</h2>
          <div className="mt-3 flex items-center gap-3" data-testid="verification">
            {employer.verification === 'verified' && <BadgeCheck size={40} strokeWidth={1.75} className="shrink-0 fill-accent text-white" aria-hidden />}
            {employer.verification === 'pending' && <Clock size={36} strokeWidth={1.75} className="shrink-0 text-warn" aria-hidden />}
            {employer.verification === 'suspended' && <ShieldAlert size={36} strokeWidth={1.75} className="shrink-0 text-danger" aria-hidden />}
            <p className={`pill ${TONE[employer.verification]}`}>{verification[0]}</p>
          </div>
          <p className="mt-3 text-sm text-muted">{verification[1]}</p>
        </Card>
      </div>

      {jobs.data && jobs.data.length === 0 && (
        <div className="rounded-card border border-dashed border-accent/40 px-6 py-10 text-center">
          <h2 className="font-display text-2xl font-bold text-accent">{t('noJobsTitle')}</h2>
          <p className="mx-auto mt-2 max-w-md text-muted">{t('noJobsBody')}</p>
          <Button asChild className="mt-5"><Link to="/jobs/new">{t('navPostJob')}</Link></Button>
        </div>
      )}
    </div>
  )
}
