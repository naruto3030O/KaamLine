import { ExternalLink, Smartphone, Sparkles, X } from 'lucide-react'
import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '@/lib/auth'
import { DEMO_ACCOUNTS, DEMO_JOBS, DEMO_PASSWORD, newEmployerValues, sendDemoFill, useDevMode } from '@/lib/demo'

/** The worker side of the demo. Set VITE_PHONE_SIM_URL on Vercel if it ever moves. */
export const PHONE_SIM_URL = import.meta.env.VITE_PHONE_SIM_URL ?? 'https://kaam-line-phone.vercel.app'

const RAINBOW = 'linear-gradient(90deg, #f7c5ee 0%, #c9f3c5 45%, #bde8ff 80%, #d2d6ff 100%)'

/**
 * Bottom-right switch for showing the site. Off: nothing demo is visible.
 * On: a small panel that fills the login, register and job forms with demo data.
 * It only fills; the presenter still presses the real button, so the demo shows the real flow.
 */
export function DevMode() {
  const [on, setOn] = useDevMode()
  const [open, setOpen] = useState(() => window.innerWidth >= 640) // on phones it starts folded so it never covers the form
  const { employer, signOut } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()

  const done = () => { if (window.innerWidth < 640) setOpen(false) }
  const goAuth = (path: '/login' | '/signup') => { if (employer) signOut(path); else navigate(path); done() }
  const fillLogin = (email: string) => { sendDemoFill('login', { email, password: DEMO_PASSWORD }); goAuth('/login') }
  const fillRegister = () => { sendDemoFill('register', newEmployerValues()); goAuth('/signup') }
  const fillJob = (values: Record<string, unknown>) => { sendDemoFill('job', values); navigate('/jobs/new'); done() }

  if (pathname === '/') return null // the starter screen stays clean; Dev Mode shows from login and sign-up on

  const row = 'flex w-full cursor-pointer items-center justify-between gap-3 rounded-xl border border-accent/15 px-3.5 py-2.5 text-left text-sm transition-colors hover:border-accent/60 focus-visible:outline-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-45 disabled:hover:border-accent/15'

  return (
    <div data-dev-mode className="pointer-events-auto fixed right-4 bottom-[max(1rem,env(safe-area-inset-bottom))] z-50 flex flex-col items-end gap-3 print:hidden">
      {on && open && (
        <section aria-label="Dev Mode" className="w-[min(20rem,calc(100vw-2rem))] overflow-hidden rounded-[1.5rem] border border-accent/15 bg-[#fffaf7] shadow-[0_20px_50px_rgba(120,40,30,.18)] [animation:fade-in_180ms_ease-out]">
          <div className="h-1" style={{ background: RAINBOW }} />
          <div className="max-h-[min(34rem,70svh)] overflow-y-auto p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-accent">Worker's phone</h2>
              <button type="button" onClick={() => setOpen(false)} aria-label="Hide demo panel"
                className="-mr-1.5 grid size-9 cursor-pointer place-items-center rounded-full text-muted hover:text-accent"><X size={18} aria-hidden /></button>
            </div>
            <p className="text-xs text-muted">How workers use Kaam Line: missed call, voice and SMS.</p>
            <a href={PHONE_SIM_URL} target="_blank" rel="noreferrer" className={`${row} mt-3`}>
              <span className="flex items-center gap-2 font-medium text-accent"><Smartphone size={16} aria-hidden /> Open the phone simulator</span>
              <ExternalLink size={14} aria-hidden className="text-muted" />
            </a>

            <div className="mt-5 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-accent">Demo accounts</h2>
            </div>
            <p className="text-xs text-muted">Fills the login. Password for all: {DEMO_PASSWORD}</p>
            <ul className="mt-3 space-y-2">
              {DEMO_ACCOUNTS.map((a) => (
                <li key={a.email}>
                  <button type="button" className={row} onClick={() => fillLogin(a.email)}>
                    <span className="font-medium text-accent">{a.name}</span>
                    <span className="text-xs text-muted">{a.note}</span>
                  </button>
                </li>
              ))}
              <li>
                <button type="button" className={`${row} border-dashed`} onClick={fillRegister}>
                  <span className="font-medium text-accent">New employer</span>
                  <span className="text-xs text-muted">Fills Register</span>
                </button>
              </li>
            </ul>

            <h2 className="mt-5 text-sm font-semibold text-accent">Job texts</h2>
            <p className="text-xs text-muted">{employer ? 'Fills Post a job with a known result.' : 'Log in first to post a job.'}</p>
            <ul className="mt-3 space-y-2">
              {DEMO_JOBS.map((j) => (
                <li key={j.id}>
                  <button type="button" className={`${row} flex-col !items-start !gap-0.5`} disabled={!employer} onClick={() => fillJob(j.values())}>
                    <span className="font-medium text-accent">{j.label}</span>
                    <span className="text-xs text-muted">{j.result}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}

      <div className="flex items-center gap-2">
        {on && !open && (
          <button type="button" onClick={() => setOpen(true)} aria-label="Show demo panel"
            className="grid size-12 cursor-pointer place-items-center rounded-full text-[#3d3a44] shadow-[0_6px_18px_rgba(90,60,120,.18)]" style={{ background: RAINBOW }}>
            <Sparkles size={18} aria-hidden />
          </button>
        )}
        <button type="button" role="switch" aria-checked={on} onClick={() => { setOn(!on); setOpen(true) }}
          className={`relative flex h-12 w-[9.25rem] cursor-pointer items-center rounded-full text-[0.95rem] font-medium text-[#3d3a44] shadow-[0_6px_18px_rgba(90,60,120,.18)] transition-[filter] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${on ? 'justify-start pl-5' : 'justify-end pr-5 saturate-[.55]'}`}
          style={{ background: RAINBOW }}>
          Dev Mode
          <span aria-hidden className={`absolute top-1.5 left-1.5 size-9 rounded-full bg-white shadow-[0_2px_6px_rgba(0,0,0,.12)] transition-transform duration-200 motion-reduce:transition-none ${on ? 'translate-x-[6.25rem]' : ''}`} />
        </button>
      </div>
    </div>
  )
}
