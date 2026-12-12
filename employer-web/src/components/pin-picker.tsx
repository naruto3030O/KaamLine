import { useQuery } from '@tanstack/react-query'
import { CircleCheck, MapPin } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Input } from '@/components/ui/input'
import { useI18n } from '@/lib/i18n'
import { searchPins, type PinResult } from '@/lib/jobs'

const same = (a: PinResult | null, b: PinResult) => !!a && a.pincode === b.pincode && a.place === b.place

/**
 * Any Indian PIN code or area name: "110030" lists Mehrauli, Lado Sarai, Ghitorni and the other localities
 * of that PIN code; the employer picks the one where the work is. The picked locality is shown to workers.
 */
export function PinPicker({ selected, onSelect, invalid }: { selected: PinResult | null; onSelect: (p: PinResult) => void; invalid?: boolean }) {
  const { t } = useI18n()
  const [text, setText] = useState('')
  const [q, setQ] = useState('')
  useEffect(() => { const t = setTimeout(() => setQ(text.trim()), 250); return () => clearTimeout(t) }, [text])
  const ready = /^\d{3,}$/.test(q) || (!/^\d+$/.test(q) && q.length >= 2) || /^99/.test(q)
  const { data, isFetching, isError } = useQuery({ queryKey: ['pins', q], queryFn: () => searchPins(q), enabled: ready, staleTime: Infinity })

  return (
    <div>
      <Input
        id="pin_search" type="search" inputMode="search" autoComplete="postal-code" value={text} aria-invalid={invalid}
        aria-describedby="pin_search-hint" placeholder={t('pinPlaceholder')}
        onChange={(e) => setText(e.target.value)}
      />
      <p id="pin_search-hint" className="mt-1 text-sm text-muted">
        {t('pinDemo')}{' '}
        <a href="https://www.geonames.org/" target="_blank" rel="noreferrer" className="whitespace-nowrap underline underline-offset-2 hover:text-accent">GeoNames</a>
      </p>
      {selected && (
        <p className="mt-3 flex flex-wrap items-center gap-x-2 text-[0.95rem] text-accent" aria-live="polite">
          <CircleCheck size={18} aria-hidden className="fill-accent text-white" /> <span className="font-semibold">{selected.place}</span>
          <span className="text-muted">{selected.pincode}, {selected.district}, {selected.state}</span>
        </p>
      )}
      <ul className="mt-2 max-h-80 space-y-1 overflow-y-auto" aria-label={t('pinMatches')} aria-busy={isFetching}>
        {isError && <li className="text-sm text-danger" role="alert">{t('pinLoadError')}</li>}
        {ready && isFetching && !data && <li className="text-sm text-muted" role="status">…</li>}
        {ready && !isError && data?.length === 0 && <li className="text-sm text-muted">{t('pinNone', { q: text })}</li>}
        {ready && data?.map((p) => (
          <li key={`${p.pincode}-${p.place}`}>
            <button
              type="button" onClick={() => onSelect(p)} aria-pressed={same(selected, p)}
              className={`flex min-h-11 w-full cursor-pointer items-center gap-2 rounded-lg border px-3 py-1.5 text-left text-sm ${same(selected, p) ? 'border-2 border-accent text-accent' : 'border-accent/30 hover:border-accent'}`}
            >
              <MapPin size={16} aria-hidden className="shrink-0 text-accent/70" />
              <span><span className="font-semibold text-accent">{p.place}</span>{' '}
                <span className="text-muted">{p.pincode}, {p.district}, {p.state}</span></span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
