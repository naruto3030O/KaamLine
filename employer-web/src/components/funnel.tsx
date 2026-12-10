import { useI18n } from '@/lib/i18n'
import type { Job } from '@/lib/jobs'

/** alerts sent -> applied -> screening -> hired: a real sequence, so it reads left to right with arrows. */
export function Funnel({ funnel }: { funnel: Job['funnel'] }) {
  const { t } = useI18n()
  const steps = [[t('fAlerted'), funnel.alerts], [t('fApplied'), funnel.applied], [t('fScreening'), funnel.screening], [t('fHired'), funnel.hired]] as const
  return (
    <ol className="mt-3 flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm" aria-label={t('hiringFunnel')}>
      {steps.map(([label, n], i) => (
        <li key={i} className="flex items-baseline gap-3">
          {i > 0 && <span aria-hidden className="text-accent/40">→</span>}
          <span><strong className="font-display text-xl text-accent">{n}</strong> <span className="text-muted">{label}</span></span>
        </li>
      ))}
    </ol>
  )
}
