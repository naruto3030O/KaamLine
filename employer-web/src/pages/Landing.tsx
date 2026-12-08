import { Link } from 'react-router-dom'
import { ShieldCheck, MessageSquareText, MapPin, PhoneCall } from 'lucide-react'
import { Logo } from '@/components/auth-shell'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { useAuth } from '@/lib/auth'

const KAAMLINE_NUMBER = '1800 000 0000 (demo number)'

const steps = [
  { icon: MessageSquareText, title: 'Post your job', body: 'Tell us the work, daily wage, place and dates. It takes about three minutes.' },
  { icon: ShieldCheck, title: 'We check it', body: 'Every listing is checked for scams and unfair terms before any worker sees it.' },
  { icon: MapPin, title: 'Nearby workers get an SMS', body: 'Only workers close to you, for your type of work, who accept your wage.' },
  { icon: PhoneCall, title: 'You meet those who say yes', body: "A worker's phone number reaches you only after they agree to share it." },
]

export default function Landing() {
  const { employer } = useAuth()
  return (
    <div>
      <header className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4">
        <Logo />
        <nav className="flex gap-2">
          {employer ? (
            <Button asChild><Link to="/dashboard">Go to dashboard</Link></Button>
          ) : (
            <>
              <Button asChild variant="ghost"><Link to="/login">Log in</Link></Button>
              <Button asChild><Link to="/signup">Sign up</Link></Button>
            </>
          )}
        </nav>
      </header>

      <main>
        <section className="mx-auto max-w-5xl px-4 py-12 sm:py-20">
          <p className="mb-3 inline-block rounded-full bg-accent-soft px-3 py-1 text-sm font-semibold text-accent">Workers never pay</p>
          <h1 className="max-w-2xl text-3xl font-bold leading-tight sm:text-5xl">Hire reliable workers near you, through a simple SMS.</h1>
          <p className="mt-4 max-w-xl text-lg text-muted">
            Kaam Line is a free job line for rural youth that works on any phone. You post a job here; matching workers nearby get it by SMS and reply with one key.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild className="px-6"><Link to="/signup">Post your first job</Link></Button>
            <Button asChild variant="outline" className="px-6"><Link to="/login">I already have an account</Link></Button>
          </div>
        </section>

        <section aria-labelledby="how" className="mx-auto max-w-5xl px-4 pb-12">
          <h2 id="how" className="mb-4 text-xl font-bold">How it works</h2>
          <ol className="grid gap-4 sm:grid-cols-2">
            {steps.map((s, i) => (
              <li key={s.title}>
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
            <h2 id="scam" className="text-lg font-bold">How to spot a scam</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              <li>Kaam Line never asks a worker for money: no fee, deposit or registration charge.</li>
              <li>Listings that ask workers to pay, or to WhatsApp a stranger, are blocked.</li>
              <li>If someone claiming to be Kaam Line asks for money, it is not us. Workers can report it by replying 0.</li>
            </ul>
            <p className="mt-3 text-sm text-muted">Kaam Line number: <strong className="text-foreground">{KAAMLINE_NUMBER}</strong></p>
          </Card>
        </section>
      </main>

      <footer className="border-t border-border py-6 text-center text-sm text-muted">
        Kaam Line prototype. Telephone and SMS are simulated in this demo.
      </footer>
    </div>
  )
}
