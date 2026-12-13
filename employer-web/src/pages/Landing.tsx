import { ArrowRight, ExternalLink } from 'lucide-react'
import { useLayoutEffect, useRef, type CSSProperties } from 'react'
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
import { PHONE_SIM_URL } from '@/components/dev-mode'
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
 * Keeps the hero tidy in every language. Tamil or Malayalam words are much longer than English ones:
 * --fit shrinks the headline until each line fits its column, and on a computer --k shrinks the
 * whole left column (all its sizes are multiples of u) until it ends inside the first screen.
 */
function useFitHero(lang: string) {
  const block = useRef<HTMLDivElement>(null)
  const inner = useRef<HTMLDivElement>(null)
  const title = useRef<HTMLHeadingElement>(null)
  useLayoutEffect(() => {
    const run = () => {
      const b = block.current, i = inner.current, h = title.current
      if (!b || !i || !h) return
      i.style.setProperty('--k', '1')
      h.style.setProperty('--fit', '1')
      h.style.setProperty('--fit', String(Math.min(1, (h.clientWidth - 2) / h.scrollWidth)))
      const frame = b.closest('.frame')
      if (!frame || getComputedStyle(b).position !== 'absolute') return
      const room = frame.getBoundingClientRect().bottom - b.getBoundingClientRect().top - frame.clientWidth * 0.012
      const k = Math.min(1, room / i.scrollHeight)
      if (k < 1) {
        i.style.setProperty('--k', String(k))
        h.style.setProperty('--fit', '1')
        h.style.setProperty('--fit', String(Math.min(1, (h.clientWidth - 2) / h.scrollWidth)))
      }
    }
    run()
    document.fonts.ready.then(run)
    document.fonts.addEventListener('loadingdone', run)
    window.addEventListener('resize', run)
    return () => { document.fonts.removeEventListener('loadingdone', run); window.removeEventListener('resize', run) }
  }, [lang])
  return { block, inner, title }
}

/**
 * Landing page. /login and /signup open their popup over this page, so the page is always the backdrop.
 */
export default function Landing() {
  const { employer } = useAuth()
  const { t, lang } = useI18n()
  const { pathname } = useLocation()
  const fit = useFitHero(lang)
  const navigate = useNavigate()
  const popup = pathname === '/login' ? 'login' : pathname === '/signup' || pathname === '/register' ? 'register' : null

  // A signed-in employer has no use for the starter screen: go straight to the dashboard.
  if (employer) return <Navigate to="/dashboard" replace />
  const close = () => navigate('/', { replace: true })

  // Sizes on computers are multiples of u (see .frame in index.css), measured from the 1920x1080 Figma frame.
  return (
    <div className="min-h-screen overflow-x-clip">
      {/* The starter screen: exactly one screen tall on a computer. The rest of the page starts below it. */}
      <div className="wash lg:flex lg:min-h-svh lg:items-center">
        <div className="frame relative mx-auto w-full lg:h-[calc(var(--u)*56.25)] lg:w-[calc(var(--u)*100)]">
          <header className="flex items-center justify-between gap-3 px-5 py-4 sm:px-8 lg:h-[calc(var(--u)*7)] lg:py-0 lg:pl-[calc(var(--u)*4.74)] lg:pr-[calc(var(--u)*7.6)]">
            <Logo className="lg:[&_img]:h-[calc(var(--u)*2.9)]" />
            <nav aria-label={t('mainNavigation')} className="absolute hidden items-center gap-[calc(var(--u)*3.6)] lg:left-[calc(var(--u)*35)] lg:flex">
              <LanguageToggle className="lg:text-[length:max(0.875rem,calc(var(--u)*0.94))]" />
              <a href="#help" className="text-sm font-medium text-accent underline-offset-4 hover:underline lg:text-[length:max(0.875rem,calc(var(--u)*0.94))]">{t('navHelp')}</a>
              <a href="#how" className="text-sm font-medium text-accent underline-offset-4 hover:underline lg:text-[length:max(0.875rem,calc(var(--u)*0.94))]">{t('navHow')}</a>
            </nav>
            <div className="flex items-center gap-1 sm:gap-3 lg:gap-[calc(var(--u)*1.6)]">
              <LanguageToggle compact className="lg:hidden" testId="lang-toggle-compact" />
              {employer ? (
                <Button asChild className="lg:min-h-[calc(var(--u)*2.4)] lg:px-[calc(var(--u)*1.5)] lg:text-[length:max(0.875rem,calc(var(--u)*0.94))]"><Link to="/dashboard">{t('goToDashboard')}</Link></Button>
              ) : (
                <>
                  <Link to="/login" className="hidden min-h-11 items-center rounded-full px-3 text-sm font-medium text-accent hover:bg-accent/5 sm:inline-flex lg:text-[length:max(0.875rem,calc(var(--u)*0.94))]">{t('logIn')}</Link>
                  <Button asChild className="min-h-10 px-5 lg:min-h-[calc(var(--u)*2.4)] lg:px-[calc(var(--u)*1.5)] lg:text-[length:max(0.875rem,calc(var(--u)*0.94))]"><Link to="/signup">{t('registerCta')}</Link></Button>
                </>
              )}
            </div>
          </header>

          <main>
            <section aria-label={t('appName')} className="px-5 pb-14 pt-6 sm:px-8 lg:static lg:p-0">
              <div ref={fit.block} className="lg:absolute lg:left-[calc(var(--u)*13.6)] lg:top-[calc(var(--u)*11.4)] lg:w-[calc(var(--u)*42)]">
               <div ref={fit.inner} style={{ '--u': 'calc(var(--uf) * var(--k, 1))' } as CSSProperties}>
                {/* One line on every screen: the size follows the screen width, and shrinks (--fit) for longer languages */}
                <h1 ref={fit.title} className={`whitespace-nowrap font-display text-[length:calc(min(4.5rem,calc((100vw-2.5rem)/10.4))*var(--fit,1))] font-bold text-accent sm:text-[length:calc(min(4.5rem,calc((100vw-4rem)/10.4))*var(--fit,1))] lg:text-[length:calc(var(--u)*3.96*var(--fit,1))] ${lang === 'en' ? 'leading-[1.02]' : 'leading-[1.2]'}`}>
                  {t('heroTitle')}
                  <span className="block font-normal italic text-coral">{t('heroTitle2')}</span>
                </h1>
                <p className="mt-5 max-w-[36rem] text-base leading-[1.6] text-muted lg:mt-[calc(var(--u)*2.2)] lg:max-w-[calc(var(--u)*40.3)] lg:text-[length:max(1rem,calc(var(--u)*1.146))]">{t('landingSub')}</p>
                <div className="mt-7 flex flex-wrap gap-3 lg:mt-[calc(var(--u)*2.4)] lg:gap-[calc(var(--u)*1)]">
                  <Button asChild className="min-h-12 whitespace-normal px-6 py-2 text-center text-[0.95rem] sm:whitespace-nowrap lg:min-h-[max(2.75rem,calc(var(--u)*3.08))] lg:px-[calc(var(--u)*1.86)] lg:text-[length:max(0.9rem,calc(var(--u)*1.07))]">
                    <Link to="/signup">{t('landingCtaPost')} <ArrowRight className="size-[1.1em]" aria-hidden /></Link>
                  </Button>
                  <Button asChild variant="outline" className="min-h-12 whitespace-normal px-6 py-2 text-center text-[0.95rem] sm:whitespace-nowrap lg:min-h-[max(2.75rem,calc(var(--u)*3.08))] lg:px-[calc(var(--u)*1.86)] lg:text-[length:max(0.9rem,calc(var(--u)*1.07))]">
                    <Link to="/login">{t('landingCtaHave')}</Link>
                  </Button>
                </div>

                <hr className="my-9 max-w-[36rem] border-accent/50 lg:mb-[calc(var(--u)*3.9)] lg:mt-[calc(var(--u)*2.95)] lg:max-w-[calc(var(--u)*40.8)]" />

                <h2 className="font-display text-[1.5rem] italic text-coral lg:text-[length:calc(var(--u)*1.72)]">{t('workersAcross')}</h2>
                <ul className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3.5 sm:grid-cols-[repeat(3,max-content)] sm:gap-x-12 lg:mt-[calc(var(--u)*1.4)] lg:grid-cols-[repeat(3,max-content)] lg:gap-x-[calc(var(--u)*3)] lg:gap-y-[calc(var(--u)*1.25)]">
                  {TRADES.map((tr) => (
                    <li key={tr.label} className="flex min-w-0 items-center gap-2 text-[0.95rem] sm:whitespace-nowrap font-medium text-accent/85 lg:gap-[calc(var(--u)*0.55)] lg:text-[length:max(0.8125rem,calc(var(--u)*0.94))]">
                      <img src={tr.icon} alt="" aria-hidden className="size-5 opacity-65 lg:size-[calc(var(--u)*1.3)]" /> {t(tr.label)}
                    </li>
                  ))}
                  <li className="flex items-center text-[0.95rem] font-medium text-accent/85 sm:whitespace-nowrap lg:text-[length:max(0.8125rem,calc(var(--u)*0.94))]">{t('tradeMore')}</li>
                </ul>
               </div>
              </div>

              {/* The three photo prints, placed as in the Figma composite. Frames and tilt are part of the images. */}
              <div className="relative mx-auto mt-12 aspect-[811/996] w-full max-w-[24rem] sm:max-w-[28rem] lg:absolute lg:left-[calc(var(--u)*56.1)] lg:top-[calc(var(--u)*9.6)] lg:mt-0 lg:w-[calc(var(--u)*37.6)] lg:max-w-none" aria-hidden>
                <img src={farmerPhoto} alt="" width={424} height={551} style={{ '--tilt': '4deg', animationDelay: '80ms' } as CSSProperties}
                  className="print absolute left-[41.1%] top-[4.9%] z-10 w-[59.6%] drop-shadow-[0_18px_24px_rgba(120,40,30,.16)]" />
                <img src={electricianPhoto} alt="" width={449} height={458} style={{ '--tilt': '-3deg', animationDelay: '380ms' } as CSSProperties}
                  className="print absolute left-[38.8%] top-[48.8%] z-20 w-[62.5%] drop-shadow-[0_18px_24px_rgba(120,40,30,.2)]" />
                <img src={tailorPhoto} alt="" width={410} height={406} style={{ '--tilt': '-5deg', animationDelay: '230ms' } as CSSProperties}
                  className="print absolute left-[0.9%] top-[35.8%] z-30 w-[57.6%] drop-shadow-[0_18px_24px_rgba(120,40,30,.22)]" />
              </div>
            </section>
          </main>
        </div>
      </div>

      <section id="how" aria-labelledby="how-title" className="scroll-mt-6">
        <div className="mx-auto max-w-[78rem] px-5 py-16 sm:px-8 lg:px-[4.5rem] lg:py-24">
          <h2 id="how-title" className="page-title">{t('howTitle')}</h2>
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

      <section id="help" aria-labelledby="help-title" className="scroll-mt-6 border-t border-accent/15">
        <div className="mx-auto grid max-w-[78rem] gap-10 px-5 py-16 sm:px-8 lg:grid-cols-[1fr_auto] lg:px-[4.5rem] lg:py-24">
          <div>
            <h2 id="help-title" className="page-title">{t('scamTitle')}</h2>
            <ul className="mt-6 max-w-[44rem] space-y-3 text-muted">
              {(['scam1', 'scam2', 'scam3'] as const).map((k) => (
                <li key={k} className="flex gap-3 leading-relaxed"><span className="mt-2.5 size-1.5 shrink-0 rounded-full bg-accent" aria-hidden />{t(k)}</li>
              ))}
            </ul>
          </div>
          <div className="self-end lg:text-right">
            <p className="text-sm text-muted">{t('kaamlineNumber')}</p>
            <p className="font-display text-3xl font-bold text-accent">1800 1800</p>
            <p className="text-sm text-muted">{t('demoNumberNote')}</p>
            <a href={PHONE_SIM_URL} target="_blank" rel="noreferrer"
              className="mt-3 inline-flex min-h-11 items-center gap-2 rounded-full border border-accent/30 px-4 text-sm font-medium text-accent transition-colors hover:border-accent hover:bg-accent/5 focus-visible:outline-2 focus-visible:outline-accent">
              {t('tryPhoneSim')} <ExternalLink size={15} aria-hidden />
            </a>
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
