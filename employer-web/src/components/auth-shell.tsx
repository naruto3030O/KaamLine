import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Briefcase } from 'lucide-react'
import { LanguageToggle } from '@/components/language-toggle'
import { useI18n } from '@/lib/i18n'

export function Logo({ className = '' }: { className?: string }) {
  const { t } = useI18n()
  return (
    <Link to="/" className={`inline-flex items-center gap-2 font-bold text-lg ${className}`}>
      <span className="grid size-8 place-items-center rounded-lg bg-accent text-white"><Briefcase size={18} aria-hidden /></span>
      {t('appName')}
    </Link>
  )
}

export function AuthShell({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col px-4 py-8">
      <div className="mb-8 flex items-center justify-between gap-2"><Logo /><LanguageToggle /></div>
      <h1 className="text-2xl font-bold">{title}</h1>
      <p className="mb-6 mt-1 text-muted">{subtitle}</p>
      {children}
    </main>
  )
}
