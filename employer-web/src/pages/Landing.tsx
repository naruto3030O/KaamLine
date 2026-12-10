import { ArrowRight } from 'lucide-react'
import type { CSSProperties } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import agriculture from '@/assets/icons/agriculture.svg'
import construction from '@/assets/icons/construction.svg'
import driver from '@/assets/icons/driver.svg'
import electrician from '@/assets/icons/electrician.svg'
import housekeeping from '@/assets/icons/housekeeping.svg'
import manufacturing from '@/assets/icons/manufacturing.svg'
import tailoring from '@/assets/icons/tailoring.svg'
import electricianPhoto from '@/assets/workers/electrician.webp'
import farmerPhoto from '@/assets/workers/farmer.webp'
import tailorPhoto from '@/assets/workers/tailor.webp'
import { AuthDialog } from '@/components/auth-dialog'
import { Logo } from '@/components/auth-shell'
import { LanguageToggle } from '@/components/language-toggle'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/lib/auth'
import { useI18n, type MsgKey } from '@/lib/i18n'
import { LoginForm } from '@/pages/Login'
import { RegisterForm } from '@/pages/Signup'

const TRADES: { icon: string; label: MsgKey }[] = [
  { icon: electrician, label: 'tradeElectrician' },
  { icon: housekeeping, label: 'tradeHousekeeper' },
  { icon: manufacturing, label: 'tradeFactory' },
  { icon: tailoring, label: 'tradeTailor' },
  { icon: agriculture, label: 'tradeFarm' },
  { icon: construction, label: 'tradeConstruction' },
  { icon: driver, label: 'tradeDriver' },
]

/**
 * Landing page. /login and /signup open their popup over this page, so the page is always the backdrop.
 */
export default function Landing() {
  const { employer } = useAuth()
  const { t } = useI18n()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const popup = pathname === '/login' ? 'login' : pathname === '/signup' || pathname === '/register' ? 'register' : null

  if (popup && employer) return <Navigate to="/dashboard" replace />
  const close = () => navigate('/', { replace: true })

  return (
    <div className="min-h-screen overflow-x-clip">
      <div className="wash">
      <header className="mx-auto flex max-w-[78rem] items-center justify-between gap-3 px-5 py-4 sm:px-8 sm:py-6">
        <Logo />
        <nav aria-label={t('mainNavigation')} className="hidden items-center gap-10 lg:flex">
          <LanguageToggle />
          <a href="#help" className="text-sm font-medium text-accent underline-offset-4 hover:underline">{t('navHelp')}</a>
          <a href="#how" className="text-sm font-medium text-accent underline-offset-4 hover:underline">{t('navHow')}</a>
        </nav>
        <div className="flex items-center gap-1 sm:gap-3">
          <LanguageToggle compact className="lg:hidden" testId="lang-toggle-compact" />
          {employer ? (
            <Button asChild><Link to="/dashboard">{t('goToDashboard')}</Link></Button>
          ) : (
            <>
              <Link to="/login" className="hidden min-h-11 items-center rounded-full px-3 text-sm font-medium text-accent hover:bg-accent-soft sm:inline-flex">{t('logIn')}</Link>
              <Button asChild className="min-h-10 px-5"><Link to="/signup">{t('registerCta')}</Link></Button>
            </>
          )}
        </div>
      </header>

      <main>
        <section aria-label={t('appName')} className="mx-auto grid max-w-[78rem] items-center gap-12 px-5 pb-16 pt-8 sm:px-8 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)] lg:gap-6 lg:pb-24 lg:pt-14">
          <div className="lg:pl-6">
            <h1 className="font-display text-[clamp(2.6rem,3.95vw,4.75rem)] font-bold leading-[1.02] text-accent">
              {t('heroTitle')}
              <span className="mt-1 block font-normal italic text-coral">{t('heroTitle2')}</span>
            </h1>
            <p className="mt-7 max-w-[36rem] text-[clamp(1rem,0.55vw+0.85rem,1.375rem)] leading-relaxed text-muted">{t('landingSub')}</p>
            <div className="mt-9 flex flex-wrap gap-3 sm:gap-4">
              <Button asChild className="min-h-12 px-7 text-base">
                <Link to="/signup">{t('landingCtaPost')} <ArrowRight size={18} aria-hidden /></Link>
              </Button>
              <Button asChild variant="outline" className="min-h-12 px-7 text-base"><Link to="/login">{t('landingCtaHave')}</Link></Button>
            </div>

            <hr className="my-10 max-w-[36rem] border-accent/50 sm:my-12" />

            <h2 className="font-display text-[clamp(1.4rem,1.6vw+0.8rem,1.9rem)] italic text-coral">{t('workersAcross')}</h2>
            <ul className="mt-5 grid max-w-[36rem] grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
              {TRADES.map((tr) => (
                <li key={tr.label} className="flex items-center gap-2.5 text-[0.95rem] font-medium text-accent/85 sm:text-base">
                  <img src={tr.icon} alt="" aria-hidden className="size-6 opacity-65" /> {t(tr.label)}
                </li>
              ))}
              <li className="flex items-center text-[0.95rem] font-medium text-accent/85 sm:text-base">{t('tradeMore')}</li>
            </ul>
          </div>

          {/* Three photo prints, overlapping as in the Figma frame. The frames and tilt are in the images. */}
          <div className="relative mx-auto aspect-[505/590] w-full max-w-[22rem] sm:max-w-[28rem] lg:w-[112%] lg:max-w-[36rem]" aria-hidden>
            <img src={farmerPhoto} alt="" width={424} height={551} style={{ '--tilt': '4deg', animationDelay: '80ms' } as CSSProperties}
              className="print absolute left-[44.5%] top-0 z-10 w-[53.5%] drop-shadow-[0_18px_24px_rgba(120,40,30,.18)]" />
            <img src={electricianPhoto} alt="" width={449} height={458} style={{ '--tilt': '-3deg', animationDelay: '380ms' } as CSSProperties}
              className="print absolute left-[39.6%] top-[47.5%] z-20 w-[59%] drop-shadow-[0_18px_24px_rgba(120,40,30,.2)]" />
            <img src={tailorPhoto} alt="" width={410} height={406} style={{ '--tilt': '-5deg', animationDelay: '230ms' } as CSSProperties}
              className="print absolute left-[1%] top-[33%] z-30 w-[53.5%] drop-shadow-[0_18px_24px_rgba(120,40,30,.22)]" />
          </div>
        </section>
      </main>
      </div>

        <section id="how" aria-labelledby="how-title" className="scroll-mt-6 border-t border-accent/15 bg-white/55">
          <div className="mx-auto max-w-[78rem] px-5 py-16 sm:px-8 lg:px-[4.5rem]">
            <h2 id="how-title" className="font-display text-[clamp(2rem,3vw,2.75rem)] font-bold text-accent">{t('howTitle')}</h2>
            <ol className="mt-10 grid gap-10 sm:grid-cols-2 lg:grid-cols-4 lg:gap-8">
              {(['1', '2', '3', '4'] as const).map((n) => (
                <li key={n}>
                  <span className="font-display text-5xl italic leading-none text-coral" aria-hidden>{n}</span>
                  <h3 className="mt-3 text-lg font-semibold text-accent">{t(`step${n}Title` as MsgKey)}</h3>
                  <p className="mt-1.5 leading-relaxed text-muted">{t(`step${n}Body` as MsgKey)}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section id="help" aria-labelledby="help-title" className="scroll-mt-6">
          <div className="mx-auto grid max-w-[78rem] gap-10 px-5 py-16 sm:px-8 lg:grid-cols-[1fr_auto] lg:px-[4.5rem]">
            <div>
              <h2 id="help-title" className="font-display text-[clamp(2rem,3vw,2.75rem)] font-bold text-accent">{t('scamTitle')}</h2>
              <ul className="mt-6 max-w-[44rem] space-y-3 text-muted">
                {(['scam1', 'scam2', 'scam3'] as const).map((k) => (
                  <li key={k} className="flex gap-3 leading-relaxed"><span className="mt-2.5 size-1.5 shrink-0 rounded-full bg-accent" aria-hidden />{t(k)}</li>
                ))}
              </ul>
            </div>
            <div className="self-end lg:text-right">
              <p className="text-sm text-muted">{t('kaamlineNumber')}</p>
              <p className="font-display text-3xl font-bold text-accent">1800 000 0000</p>
              <p className="text-sm text-muted">{t('demoNumberNote')}</p>
            </div>
          </div>
        </section>

      <footer className="border-t border-accent/15 px-5 py-6 text-center text-sm text-muted">{t('footer')}</footer>

      <AuthDialog open={popup === 'login'} onClose={close} title={t('loginTitle')} subtitle={t('loginWelcome')}>
        <LoginForm />
      </AuthDialog>
      <AuthDialog open={popup === 'register'} onClose={close} title={t('registerTitle')} subtitle={t('registerSub')} wide>
        <RegisterForm />
      </AuthDialog>
    </div>
  )
}
