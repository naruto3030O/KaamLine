import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/lib/auth'
import { fetchApplicants } from '@/lib/applicants'
import { fetchComplaints } from '@/lib/complaints'
import { fetchJobs } from '@/lib/jobs'

const verificationText = {
  pending: { label: 'Verification pending', body: 'An admin will check your business. You can post jobs meanwhile; unverified employers get a stricter scam check.', tone: 'bg-warn-soft text-warn' },
  verified: { label: 'Verified employer', body: 'Your business has been verified.', tone: 'bg-accent-soft text-accent' },
  suspended: { label: 'Account suspended', body: 'Your account is suspended after worker complaints. Contact Kaam Line support.', tone: 'bg-danger-soft text-danger' },
} as const

export default function Dashboard() {
  const { employer } = useAuth()
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: fetchJobs, enabled: !!employer })
  const apps = useQuery({ queryKey: ['applications', '', ''], queryFn: () => fetchApplicants(), enabled: !!employer })
  const complaints = useQuery({ queryKey: ['complaints'], queryFn: fetchComplaints, enabled: !!employer })
  if (!employer) return null
  const openComplaints = complaints.data?.filter((c) => c.status === 'open').length
  const startOfToday = new Date().setHours(0, 0, 0, 0)
  const newApplicants = apps.data?.filter((a) => a.status === 'applied').length
  const screenings = apps.data?.filter((a) => a.status === 'screening' && a.screening_at && new Date(a.screening_at).getTime() >= startOfToday && new Date(a.screening_at).getTime() < startOfToday + 7 * 864e5).length
  const openJobs = jobs.data?.filter((j) => j.status === 'published').length
  const v = verificationText[employer.verification]

  // A dash means the number has not loaded yet. It is never an invented zero.
  const stats: { label: string; note: string; value?: number }[] = [
    { label: 'Open jobs', note: 'Published and alerting workers', value: openJobs },
    { label: 'New applicants', note: 'Workers who said yes to your job', value: newApplicants },
    { label: 'Screenings this week', note: 'Workers you invited, next 7 days', value: screenings },
    { label: 'Open complaints', note: 'Reports from workers', value: openComplaints },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Hello, {employer.contact_name}</h1>
        <p className="text-muted">{employer.business_name}</p>
      </div>

      <section aria-label="Summary" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map((s) => (
          <Card key={s.label}>
            <p className="text-sm text-muted">{s.label}</p>
            <p className="mt-1 text-3xl font-bold" aria-label={s.value === undefined ? 'No data yet' : undefined}>{s.value ?? '—'}</p>
            <p className="mt-1 text-xs text-muted">{s.note}</p>
          </Card>
        ))}
      </section>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h2 className="font-semibold">Trust score</h2>
          <p className="mt-1 text-4xl font-bold">{employer.trust_score}<span className="text-lg font-normal text-muted"> / 100</span></p>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-border" role="progressbar" aria-valuenow={employer.trust_score} aria-valuemin={0} aria-valuemax={100} aria-label="Trust score">
            <div className="h-full bg-accent" style={{ width: `${employer.trust_score}%` }} />
          </div>
          <p className="mt-3 text-sm text-muted">Starts at 50. +20 when verified, +5 for each job finished all good. Open complaints take off 10 (paid less, unsafe) or 20 (not paid, asked for money).</p>
        </Card>
        <Card>
          <h2 className="font-semibold">Verification</h2>
          <p className={`mt-2 inline-block rounded-full px-3 py-1 text-sm font-semibold ${v.tone}`}>{v.label}</p>
          <p className="mt-3 text-sm text-muted">{v.body}</p>
        </Card>
      </div>

      {jobs.data && jobs.data.length === 0 && <Card className="text-center">
        <h2 className="text-lg font-semibold">No jobs yet</h2>
        <p className="mx-auto mt-1 max-w-md text-muted">Post your first job and we will alert matching workers near you.</p>
        <Button asChild className="mt-4"><Link to="/jobs/new">Post a job</Link></Button>
      </Card>}
    </div>
  )
}
