import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Funnel } from '@/components/funnel'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { useI18n, type MsgKey } from '@/lib/i18n'
import { fetchJobs, STATUS_LABEL } from '@/lib/jobs'

export default function MyJobs() {
  const { t } = useI18n()
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['jobs'], queryFn: fetchJobs })
  return (
    <div>
      <div className="mb-4 flex items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">{t('myJobsTitle')}</h1>
        <Button asChild><Link to="/jobs/new">{t('navPostJob')}</Link></Button>
      </div>
      {isPending && <p className="text-muted" role="status">{t('loadingJobs')}</p>}
      {isError && (
        <Card className="border-danger/30 bg-danger-soft"><p role="alert" className="text-danger">{t('jobsLoadError')}</p>
          <Button variant="outline" className="mt-3" onClick={() => refetch()}>{t('tryAgain')}</Button></Card>
      )}
      {data?.length === 0 && (
        <Card className="text-center"><h2 className="font-semibold">{t('noJobsTitle')}</h2>
          <p className="mt-1 text-muted">{t('jobsEmptyBody')}</p>
          <Button asChild className="mt-4"><Link to="/jobs/new">{t('postFirstJob')}</Link></Button></Card>
      )}
      <ul className="space-y-3">
        {data?.map((j) => (
          <li key={j.id}>
            <Link to={`/jobs/${j.id}`} className="block rounded-card border border-border bg-surface p-4 hover:bg-accent-soft/40">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-semibold">{j.title}</h2>
                <span className={`rounded-full px-3 py-0.5 text-xs font-semibold ${STATUS_LABEL[j.status].tone}`}>{t(`job.${j.status}` as MsgKey)}</span>
              </div>
              <p className="mt-1 text-sm text-muted">{t(`cat.${j.category}` as MsgKey)} · ₹{j.daily_wage}/{t('perDay')} · {j.village} · {t('jobCode', { code: j.job_code })}</p>
              {(j.status === 'published' || j.status === 'closed') && <Funnel funnel={j.funnel} />}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
