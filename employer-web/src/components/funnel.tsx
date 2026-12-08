import type { Job } from '@/lib/jobs'

/** alerts sent -> applied -> screening -> hired */
export function Funnel({ funnel }: { funnel: Job['funnel'] }) {
  const steps = [['Alerted', funnel.alerts], ['Applied', funnel.applied], ['Screening', funnel.screening], ['Hired', funnel.hired]] as const
  return (
    <ol className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm" aria-label="Hiring funnel">
      {steps.map(([label, n], i) => (
        <li key={label} className="flex items-center gap-2">
          {i > 0 && <span aria-hidden className="text-muted">→</span>}
          <span><strong>{n}</strong> <span className="text-muted">{label}</span></span>
        </li>
      ))}
    </ol>
  )
}
