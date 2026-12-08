import { useI18n } from '@/lib/i18n'
import type { Job } from '@/lib/jobs'

/** alerts sent -> applied -> screening -> hired */
export function Funnel({ funnel }: { funnel: Job['funnel'] }) {
  const { t } = useI18n()
  const steps = [[t('fAlerted'), funnel.alerts], [t('fApplied'), funnel.applied], [t('fScreening'), funnel.screening], [t('fHired'), funnel.hired]] as const
  return (
    <ol className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm" aria-label={t('hiringFunnel')}>
      {steps.map(([label, n], i) => (
        <li key={i} className="flex items-center gap-2">
          {i > 0 && <span aria-hidden className="text-muted">→</span>}
          <span><strong>{n}</strong> <span className="text-muted">{label}</span></span>
        </li>
      ))}
    </ol>
  )
}
