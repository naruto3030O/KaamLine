import { useEffect, useRef, useState } from 'react'
import { Pause, Play } from 'lucide-react'
import { AdminOnly } from '@/components/admin-only'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { AGENT_LABEL, fetchEvents, type AgentEvent } from '@/lib/admin'

const KEEP = 200
const IST = { timeZone: 'Asia/Kolkata' } as const
const day = (d: Date) => d.toLocaleDateString('en-IN', IST)
/** Time in IST; adds the date when the event was not today. */
const time = (iso: string) => {
  const d = new Date(iso)
  const t = d.toLocaleTimeString('en-IN', { ...IST, hour: 'numeric', minute: '2-digit', second: '2-digit' })
  return day(d) === day(new Date()) ? t : `${d.toLocaleDateString('en-IN', { ...IST, day: 'numeric', month: 'short' })}, ${t}`
}

/** Live agent activity: polls for events newer than the last one it has, every 2 seconds. */
export default function AdminFeed() {
  const [events, setEvents] = useState<AgentEvent[]>([])
  const [live, setLive] = useState(true)
  const [error, setError] = useState(false)
  const [fresh, setFresh] = useState<Set<number>>(new Set())
  const lastId = useRef<number | undefined>(undefined)

  useEffect(() => {
    if (!live) return
    let stop = false
    const tick = async () => {
      try {
        const batch = await fetchEvents(lastId.current)
        if (stop) return
        setError(false)
        if (batch.length) {
          const first = lastId.current === undefined
          lastId.current = batch[batch.length - 1].id
          setEvents((prev) => [...batch.slice().reverse(), ...prev].slice(0, KEEP))
          if (!first) setFresh(new Set(batch.map((e) => e.id)))
        }
      } catch { if (!stop) setError(true) }
    }
    tick()
    const t = setInterval(tick, 2000)
    return () => { stop = true; clearInterval(t) }
  }, [live])

  return (
    <AdminOnly>
      <div className="max-w-3xl">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold">Live agent activity</h1>
            <p className="text-muted">What each agent does, as it happens. Newest first.</p>
          </div>
          <div className="flex items-center gap-3">
            <span className="flex items-center gap-2 text-sm" role="status">
              <span aria-hidden className={`size-2.5 rounded-full ${live && !error ? 'bg-accent animate-pulse' : 'bg-muted'}`} />
              {error ? 'Connection lost, retrying' : live ? 'Live' : 'Paused'}
            </span>
            <Button variant="outline" onClick={() => setLive(!live)}>{live ? <><Pause size={16} aria-hidden /> Pause</> : <><Play size={16} aria-hidden /> Resume</>}</Button>
          </div>
        </div>
        {events.length === 0 && !error && <Card className="mt-4 text-center"><p className="text-muted">No agent activity yet. Post a job or let a worker register to see it here.</p></Card>}
        <ol className="mt-4 space-y-2" aria-live="polite" aria-relevant="additions">
          {events.map((e) => (
            <li key={e.id} className={`flex gap-3 rounded-lg border bg-surface p-3 transition-colors ${fresh.has(e.id) ? 'border-accent bg-accent-soft' : 'border-border'}`}>
              <time className="w-24 shrink-0 text-xs tabular-nums text-muted" dateTime={e.created_at}>{time(e.created_at)}</time>
              <div className="min-w-0">
                <span className="mr-2 inline-block rounded-full border border-border px-2 py-0.5 text-xs font-semibold">{AGENT_LABEL[e.agent] ?? e.agent}</span>
                <span className="text-sm">{e.summary}</span>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </AdminOnly>
  )
}
