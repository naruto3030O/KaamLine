import { useIsFetching, useIsMutating } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { onSlowRequest } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/** A grey-pink block in the shape of text or a card while data loads. */
export function Skeleton({ className }: { className?: string }) {
  return <span aria-hidden className={cn('skeleton block', className)} />
}

/** Placeholder rows for a list page (My jobs, Applicants, Complaints). */
export function ListSkeleton({ rows = 3, label }: { rows?: number; label: string }) {
  return (
    <div role="status" aria-label={label} className="divide-y divide-accent/10 border-y border-accent/15">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="space-y-3 py-6">
          <Skeleton className="h-6 w-1/3" />
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-4 w-1/2" />
        </div>
      ))}
    </div>
  )
}

/** Placeholder for one job's page. */
export function DetailSkeleton({ label }: { label: string }) {
  return (
    <div role="status" aria-label={label} className="space-y-6">
      <Skeleton className="h-4 w-28" />
      <Skeleton className="h-11 w-2/3" />
      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-4"><Skeleton className="h-28" /><Skeleton className="h-64" /></div>
        <div className="space-y-4"><Skeleton className="h-36" /><Skeleton className="h-56" /></div>
      </div>
    </div>
  )
}

/** Thin coral bar at the very top while anything is loading or saving. Waits 150 ms so quick loads show nothing. */
export function TopProgress() {
  const busy = useIsFetching() + useIsMutating() > 0
  const [show, setShow] = useState(false)
  useEffect(() => {
    if (!busy) { const t = setTimeout(() => setShow(false), 0); return () => clearTimeout(t) }
    const t = setTimeout(() => setShow(true), 150)
    return () => clearTimeout(t)
  }, [busy])
  if (!show) return null
  return (
    <div aria-hidden className="pointer-events-none fixed inset-x-0 top-0 z-[70] h-[3px] overflow-hidden bg-coral/20">
      <div className="progress-run h-full w-1/3 rounded-full bg-gradient-to-r from-coral to-accent" />
    </div>
  )
}

/** The free server sleeps when nobody uses it. If a request takes long, say why instead of looking broken. */
export function SlowServerNotice() {
  const { t } = useI18n()
  const [slow, setSlow] = useState(false)
  useEffect(() => onSlowRequest(setSlow), [])
  if (!slow) return null
  return (
    <div role="status" className="fade-in fixed inset-x-0 bottom-24 z-[70] mx-auto w-fit max-w-[calc(100vw-2rem)] rounded-full border border-accent/20 bg-[#fffaf7] px-5 py-2.5 text-sm text-accent shadow-[0_12px_30px_rgba(120,40,30,.15)]">
      {t('serverWaking')}
    </div>
  )
}
