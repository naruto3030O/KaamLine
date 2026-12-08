import { Activity, BarChart3, BadgeCheck, Briefcase, Building2, ClipboardList, LayoutDashboard, LogOut, Menu, MessageSquareWarning, PhoneOff, PlusCircle, ShieldCheck, Users, X } from 'lucide-react'
import { useState } from 'react'
import { Navigate, NavLink, Outlet } from 'react-router-dom'
import { Logo } from '@/components/auth-shell'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/lib/auth'
import { cn } from '@/lib/utils'

const nav = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/jobs/new', label: 'Post a job', icon: PlusCircle },
  { to: '/jobs', label: 'My jobs', icon: ClipboardList },
  { to: '/applicants', label: 'Applicants', icon: Users },
  { to: '/complaints', label: 'Complaints', icon: MessageSquareWarning },
]

const adminNav = [
  { to: '/admin/metrics', label: 'Impact', icon: BarChart3 },
  { to: '/admin/feed', label: 'Live agent feed', icon: Activity },
  { to: '/admin', label: 'Review queue', icon: ShieldCheck },
  { to: '/admin/complaints', label: 'All complaints', icon: MessageSquareWarning },
  { to: '/admin/employers', label: 'Employers', icon: Building2 },
  { to: '/admin/workers', label: 'Workers (ITI)', icon: BadgeCheck },
  { to: '/admin/fraud', label: 'Fraud reports', icon: PhoneOff },
]

export default function AppLayout() {
  const { employer, loading, signOut } = useAuth()
  const [open, setOpen] = useState(false)

  if (loading) return <div className="grid min-h-screen place-items-center text-muted" role="status">Loading your account…</div>
  if (!employer) return <Navigate to="/login" replace />

  const list = (items: typeof nav) => (
    <ul className="space-y-1">
      {items.map((n) => (
        <li key={n.to}>
          <NavLink
            to={n.to}
            end={n.to === '/jobs' || n.to === '/admin'}
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              cn('flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium hover:bg-accent-soft', isActive && 'bg-accent-soft text-accent')
            }
          >
            <n.icon size={18} aria-hidden /> {n.label}
          </NavLink>
        </li>
      ))}
    </ul>
  )
  const links = (
    <>
      {list(nav)}
      {employer.role === 'admin' && (
        <>
          <p className="mb-1 mt-5 px-3 text-xs font-semibold uppercase tracking-wide text-muted">Admin</p>
          {list(adminNav)}
        </>
      )}
    </>
  )

  return (
    <div className="min-h-screen md:grid md:grid-cols-[16rem_1fr]">
      <aside className="hidden border-border bg-surface md:block md:border-r" aria-label="Main navigation">
        <div className="hidden p-4 md:block"><Logo /></div>
        <nav className="p-3">{links}</nav>
      </aside>

      <div className="flex min-w-0 flex-col">
        <header className="flex items-center justify-between gap-2 border-b border-border bg-surface px-4 py-2">
          <div className="flex items-center gap-2 md:hidden">
            <Button variant="ghost" className="px-2" aria-label={open ? 'Close menu' : 'Open menu'} aria-expanded={open} onClick={() => setOpen(!open)}>
              {open ? <X size={20} /> : <Menu size={20} />}
            </Button>
            <Logo />
          </div>
          <p className="ml-auto hidden min-w-0 truncate text-sm sm:block">
            <Briefcase size={14} className="mr-1 inline" aria-hidden />{employer.business_name}
          </p>
          <Button variant="outline" onClick={signOut}><LogOut size={16} aria-hidden /> Log out</Button>
        </header>
        {open && <nav className="border-b border-border bg-surface p-3 md:hidden" aria-label="Main navigation">{links}</nav>}
        <main className="mx-auto w-full max-w-5xl flex-1 p-4 sm:p-6"><Outlet /></main>
      </div>
    </div>
  )
}
