import { Link } from 'react-router-dom'
import { ShieldCheck, MessageSquareText, MapPin, PhoneCall } from 'lucide-react'
import { Logo } from '@/components/auth-shell'
import { LanguageToggle } from '@/components/language-toggle'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'

export default function Landing() {
  const { employer } = useAuth()
  const { t } = useI18n()
  const steps = [
    { icon: MessageSquareText, title: t('step1Title'), body: t('step1Body') },
    { icon: ShieldCheck, title: t('step2Title'), body: t('step2Body') },
    { icon: MapPin, title: t('step3Title'), body: t('step3Body') },
    { icon: PhoneCall, title: t('step4Title'), body: t('step4Body') },
  ]
  return (
    <div>
      <header className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-2 px-4 py-4">
        <Logo />
        <nav className="flex flex-wrap items-center gap-1">
          <LanguageToggle />
          {employer ? (
            <Button asChild><Link to="/dashboard">{t('goToDashboard')}</Link></Button>
          ) : (
            <>
              <Button asChild variant="ghost"><Link to="/login">{t('logIn')}</Link></Button>
              <Button asChild><Link to="/signup">{t('signUp')}</Link></Button>
            </>
          )}
        </nav>
      </header>

      <main>
        <section className="mx-auto max-w-5xl px-4 py-12 sm:py-20">
          <p className="mb-3 inline-block rounded-full bg-accent-soft px-3 py-1 text-sm font-semibold text-accent">{t('landingBadge')}</p>
          <h1 className="max-w-2xl text-3xl font-bold leading-tight sm:text-5xl">{t('landingHero')}</h1>
          <p className="mt-4 max-w-xl text-lg text-muted">{t('landingSub')}</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild className="px-6"><Link to="/signup">{t('landingCtaPost')}</Link></Button>
            <Button asChild variant="outline" className="px-6"><Link to="/login">{t('landingCtaHave')}</Link></Button>
          </div>
        </section>

        <section aria-labelledby="how" className="mx-auto max-w-5xl px-4 pb-12">
          <h2 id="how" className="mb-4 text-xl font-bold">{t('howTitle')}</h2>
          <ol className="grid gap-4 sm:grid-cols-2">
            {steps.map((s, i) => (
              <li key={i}>
                <Card className="flex h-full gap-4">
                  <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-accent-soft text-accent"><s.icon size={20} aria-hidden /></span>
                  <div>
                    <h3 className="font-semibold">{i + 1}. {s.title}</h3>
                    <p className="mt-1 text-muted">{s.body}</p>
                  </div>
                </Card>
              </li>
            ))}
          </ol>
        </section>

        <section aria-labelledby="scam" className="mx-auto max-w-5xl px-4 pb-16">
          <Card className="bg-warn-soft border-warn/20">
            <h2 id="scam" className="text-lg font-bold">{t('scamTitle')}</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li>{t('scam1')}</li>
              <li>{t('scam2')}</li>
              <li>{t('scam3')}</li>
            </ul>
            <p className="mt-3 text-sm text-muted">{t('kaamlineNumber')} <strong className="text-foreground">{t('demoNumber')}</strong></p>
          </Card>
        </section>
      </main>

      <footer className="border-t border-border py-6 text-center text-sm text-muted">{t('footer')}</footer>
    </div>
  )
}
