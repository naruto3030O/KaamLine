import { useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { LogOut, Menu, X } from 'lucide-react'
import { Suspense, useEffect, useState } from 'react'
import { Navigate, NavLink, Outlet, useLocation } from 'react-router-dom'
import { Logo } from '@/components/auth-shell'
import { LanguageToggle } from '@/components/language-toggle'
import { ListSkeleton } from '@/components/loading'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'
import { fetchApplicants } from '@/lib/applicants'
import { useAuth } from '@/lib/auth'
import { fetchComplaints } from '@/lib/complaints'
import { useI18n, type MsgKey } from '@/lib/i18n'
import { fetchJobs } from '@/lib/jobs'
import { cn } from '@/lib/utils'

const nav: { to: string; key: MsgKey; end?: boolean }[] = [
  { to: '/dashboard', key: 'navDashboard' },
  { to: '/jobs/new', key: 'navPostJob' },
  { to: '/jobs', key: 'navMyJobs', end: true },
  { to: '/applicants', key: 'navApplicants' },
  { to: '/complaints', key: 'navComplaints' },
]

// Admin pages are for Kaam Line staff and stay in English. Staff get their own top bar, not the employer one.
const adminNav = [
  { to: '/admin', label: 'Review queue', end: true },
  { to: '/admin/metrics', label: 'Impact' },
  { to: '/admin/feed', label: 'Live feed' },
  { to: '/admin/complaints', label: 'Complaints' },
  { to: '/admin/employers', label: 'Verify companies' },
  { to: '/admin/workers', label: 'Workers' },
  { to: '/admin/fraud', label: 'Fraud reports' },
]

const linkClass = ({ isActive }: { isActive: boolean }) => cn(
  'inline-flex min-h-11 items-center whitespace-nowrap text-[0.9375rem] text-accent underline-offset-[10px] decoration-2 decoration-coral hover:underline',
  isActive && 'font-semibold underline',
)

/** The app frame: the same wash and top bar as the landing page. No sidebar. */
/** Start loading the lists every page needs as soon as the app opens, so opening a page is instant. */
function prefetchPages(qc: QueryClient) {
  qc.prefetchQuery({ queryKey: ['jobs'], queryFn: fetchJobs })
  qc.prefetchQuery({ queryKey: ['applications', '', ''], queryFn: () => fetchApplicants() })
  qc.prefetchQuery({ queryKey: ['complaints'], queryFn: fetchComplaints })
}

export default function AppLayout() {
  const { employer, loading, signOut } = useAuth()
  const qc = useQueryClient()
  const signedIn = !!employer
  useEffect(() => { if (signedIn) prefetchPages(qc) }, [signedIn, qc])
  const { t } = useI18n()
  const { pathname } = useLocation()
  // The menu remembers the page it was opened on, so it closes by itself when you go to another page.
  const [openOn, setOpenOn] = useState<string | null>(null)
  const open = openOn === pathname
  const setOpen = (o: boolean) => setOpenOn(o ? pathname : null)

  const isAdmin = employer?.role === 'admin'
  // Jobs waiting for an admin: shown on the tab, and where staff land when there are any.
  const queue = useQuery({
    queryKey: ['review-queue'], queryFn: () => api<unknown[]>('/review-queue', { prefix: 'admin' }),
    enabled: isAdmin, refetchInterval: 30000,
  })
  const waiting = queue.data?.length ?? 0

  if (loading) return <div className="grid min-h-screen place-items-center text-muted" role="status">{t('loadingAccount')}</div>
  if (!employer) return <Navigate to="/login" replace />

  const inAdmin = pathname.startsWith('/admin')
  if (isAdmin && !inAdmin) {
    if (queue.isPending) return <div className="grid min-h-screen place-items-center text-muted" role="status">{t('loadingAccount')}</div>
    return <Navigate to={waiting > 0 ? '/admin' : '/admin/metrics'} replace />
  }
  const links = isAdmin
    ? adminNav.map((n) => (
      <NavLink key={n.to} to={n.to} end={n.end} className={linkClass}>
        {n.label}
        {n.to === '/admin' && waiting > 0 && (
          <span className="ml-1.5 inline-grid min-w-5 place-items-center rounded-full bg-accent px-1.5 text-xs font-semibold text-white no-underline" aria-label={`${waiting} waiting`}>{waiting}</span>
        )}
      </NavLink>
    ))
    : nav.map((n) => <NavLink key={n.to} to={n.to} end={n.end} className={linkClass}>{t(n.key)}</NavLink>)

  return (
    <div className="relative isolate min-h-screen overflow-x-clip">
      <div className="wash fixed inset-0 -z-10" aria-hidden />

      <header className="mx-auto flex max-w-[90rem] items-center justify-between gap-4 px-5 py-4 sm:px-8 lg:py-6">
        <Logo />
        <nav aria-label={t('mainNavigation')} className={cn('hidden items-center', isAdmin ? 'gap-6 xl:flex' : 'gap-8 lg:flex xl:gap-10')}>
          {links}
        </nav>
        <div className="flex items-center gap-1 sm:gap-2">
          <LanguageToggle compact />
          <Button variant="outline" className={cn('hidden', isAdmin ? 'xl:inline-flex' : 'lg:inline-flex')} onClick={() => signOut()}><LogOut size={16} aria-hidden /> {t('logOut')}</Button>
          <button type="button" className={cn('grid size-11 cursor-pointer place-items-center rounded-full text-accent hover:bg-accent/5', isAdmin ? 'xl:hidden' : 'lg:hidden')}
            aria-label={open ? t('closeMenu') : t('openMenu')} aria-expanded={open} aria-controls="mobile-nav" onClick={() => setOpen(!open)}>
            {open ? <X size={24} aria-hidden /> : <Menu size={24} aria-hidden />}
          </button>
        </div>
      </header>

      {open && (
        <nav id="mobile-nav" aria-label={t('mainNavigation')} className={cn('mx-5 mb-4 rounded-card border border-accent/20 px-5 py-3 sm:mx-8', isAdmin ? 'xl:hidden' : 'lg:hidden')}>
          <ul className="divide-y divide-accent/10">
            {links.map((l) => <li key={l.key}>{l}</li>)}
            <li className="pt-3"><Button variant="outline" className="w-full" onClick={() => signOut()}><LogOut size={16} aria-hidden /> {t('logOut')}</Button></li>
          </ul>
        </nav>
      )}

      <main className="mx-auto w-full max-w-[72rem] px-5 pb-20 pt-6 sm:px-8 lg:pt-10">
        {/* key: each page settles in when you arrive. Suspense: a page's code is fetched the first time it opens. */}
        <div key={pathname} className="page-in">
          <Suspense fallback={<ListSkeleton label={t('loadingAccount')} />}><Outlet /></Suspense>
        </div>
      </main>
    </div>
  )
}
