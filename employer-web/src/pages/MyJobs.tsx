import { useQuery } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Funnel } from '@/components/funnel'
import { Button } from '@/components/ui/button'
import { EmptyState, ErrorState } from '@/components/states'
import { useI18n, type MsgKey } from '@/lib/i18n'
import { ListSkeleton } from '@/components/loading'
import { fetchJobs, STATUS_LABEL } from '@/lib/jobs'

export default function MyJobs() {
  const { t } = useI18n()
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ['jobs'], queryFn: fetchJobs })
  return (
    <div>
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <h1 className="page-title">{t('myJobsTitle')}</h1>
        <Button asChild className="min-h-12 px-6"><Link to="/jobs/new"><Plus size={18} aria-hidden /> {t('navPostJob')}</Link></Button>
      </div>
      {isPending && <ListSkeleton label={t('loadingJobs')} />}
      {isError && <ErrorState text={t('jobsLoadError')} onRetry={() => refetch()} />}
      {data?.length === 0 && (
        <EmptyState title={t('noJobsTitle')} body={t('jobsEmptyBody')}>
          <Button asChild><Link to="/jobs/new">{t('postFirstJob')}</Link></Button>
        </EmptyState>
      )}
      <ul className="border-t border-accent/20">
        {data?.map((j) => (
          <li key={j.id} className="border-b border-accent/20">
            <Link to={`/jobs/${j.id}`} className="group block py-5 sm:px-2">
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
                <h2 className="text-lg font-semibold text-accent group-hover:underline">{j.title}</h2>
                <span className={`pill ${STATUS_LABEL[j.status].tone}`}>{t(`job.${j.status}` as MsgKey)}</span>
              </div>
              <p className="mt-1 text-sm text-muted">
                {t(`cat.${j.category}` as MsgKey)}<span className="mx-2 text-accent/30" aria-hidden>|</span>{j.pay_unit === 'month' && j.monthly_salary ? t('metaMonth', { salary: j.monthly_salary }) : `₹${j.daily_wage}/${t('perDay')}`}
                {j.job_length !== 'short' && (<><span className="mx-2 text-accent/30" aria-hidden>|</span>{t(`len.${j.job_length}` as MsgKey)}</>)}
                <span className="mx-2 text-accent/30" aria-hidden>|</span>{j.village}<span className="mx-2 text-accent/30" aria-hidden>|</span>{t('jobCode', { code: j.job_code })}
                {j.status === 'published' && j.apply_by && (<><span className="mx-2 text-accent/30" aria-hidden>|</span>
                  {j.applications_open ? t('metaApplyBy', { date: j.apply_by }) : <span className="font-medium text-accent">{t('pillApplyClosed')}</span>}</>)}
              </p>
              {(j.status === 'published' || j.status === 'closed') && <Funnel funnel={j.funnel} />}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
