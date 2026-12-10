import { Link } from 'react-router-dom'
import logo from '@/assets/logo.svg'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/** The Kaam Line logo from the Figma file. Links home. */
export function Logo({ className = '' }: { className?: string }) {
  const { t } = useI18n()
  return (
    <Link to="/" className={cn('inline-flex shrink-0 items-center rounded-md', className)}>
      <img src={logo} alt={t('appName')} width={186} height={57} className="h-10 w-auto sm:h-12" />
    </Link>
  )
}
