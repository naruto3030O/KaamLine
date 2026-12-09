import { useQuery } from '@tanstack/react-query'
import { MapPin } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Input } from '@/components/ui/input'
import { useI18n } from '@/lib/i18n'
import { searchPins, type PinResult } from '@/lib/jobs'

export function PinPicker({ selected, onSelect, invalid }: { selected: PinResult | null; onSelect: (p: PinResult) => void; invalid?: boolean }) {
  const { t } = useI18n()
  const [text, setText] = useState('')
  const [q, setQ] = useState('')
  useEffect(() => { const t = setTimeout(() => setQ(text), 250); return () => clearTimeout(t) }, [text])
  const { data, isFetching, isError } = useQuery({ queryKey: ['pins', q], queryFn: () => searchPins(q) })

  return (
    <div>
      <Input
        id="pin_search" type="search" inputMode="search" autoComplete="off" value={text} aria-invalid={invalid}
        aria-describedby="pin_search-hint" placeholder={t('pinPlaceholder')}
        onChange={(e) => setText(e.target.value)}
      />
      <p id="pin_search-hint" className="mt-1 text-sm text-muted">{t('pinDemo')}</p>
      <ul className="mt-2 space-y-1" aria-label={t('pinMatches')} aria-busy={isFetching}>
        {isError && <li className="text-sm text-danger" role="alert">{t('pinLoadError')}</li>}
        {!isError && data?.length === 0 && <li className="text-sm text-muted">{t('pinNone', { q: text })}</li>}
        {data?.map((p) => (
          <li key={p.pincode}>
            <button
              type="button" onClick={() => onSelect(p)} aria-pressed={selected?.pincode === p.pincode}
              className={`flex min-h-11 w-full cursor-pointer items-center gap-2 rounded-lg border px-3 text-left text-sm ${selected?.pincode === p.pincode ? 'border-accent bg-accent-soft' : 'border-border bg-surface hover:bg-accent-soft'}`}
            >
              <MapPin size={16} aria-hidden /> <span className="font-semibold">{p.pincode}</span> {p.village}, {p.district}
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
