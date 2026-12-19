import { useEffect, useRef } from 'react';
import { Languages, MessagesSquare, Trash2 } from 'lucide-react';
import { usePhoneStore, type TranscriptEntry } from '../store/phoneStore';

/**
 * Left column: the call as it is spoken, and the same call in English, as chat bubbles.
 * Kaam Line speaks on the left, the worker on the right; system notes are small and centred.
 */
export function Transcript() {
  const transcript = usePhoneStore((s) => s.transcript);
  const clearTranscript = usePhoneStore((s) => s.clearTranscript);
  const english = transcript.filter((t) => t.who !== 'system');

  return (
    <div className="flex flex-col gap-5">
      <Card
        title="The call"
        icon={<MessagesSquare className="h-4 w-4" aria-hidden />}
        empty="Dial 18001800 on the phone. What Kaam Line says and what the worker answers appears here."
        items={transcript}
        text={(t) => t.text}
        action={
          transcript.length > 0 && (
            <button type="button" onClick={clearTranscript} aria-label="Clear the conversation"
              className="grid h-8 w-8 cursor-pointer place-items-center rounded-full text-[var(--kl-muted)] transition hover:bg-[var(--kl-accent)]/8 hover:text-[var(--kl-accent)]">
              <Trash2 className="h-4 w-4" aria-hidden />
            </button>
          )
        }
      />
      <Card
        title="In English"
        icon={<Languages className="h-4 w-4" aria-hidden />}
        empty="Above conversation in English"
        items={english}
        text={(t) => t.englishText || t.text}
      />
    </div>
  );
}

function Card({ title, icon, empty, items, text, action }: {
  title: string; icon: React.ReactNode; empty: string; items: TranscriptEntry[]
  text: (t: TranscriptEntry) => string; action?: React.ReactNode
}) {
  const ref = useRef<HTMLDivElement | null>(null);
  // Follow the newest message: whenever the list grows or a message changes (a translation arriving),
  // scroll to the bottom. If the tester scrolled up to read, leave them there until they come back down.
  const stick = useRef(true);
  const last = items[items.length - 1];
  const signature = `${items.length}|${last?.id}|${last ? text(last) : ''}`;
  useEffect(() => {
    const el = ref.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;   // instant: a smooth scroll would look like the tester scrolling up
  }, [signature]);
  return (
    <section className="kl-card flex flex-col p-4" aria-label={title}>
      <div className="mb-3 flex items-center justify-between px-1">
        <h2 className="kl-label flex items-center gap-2">{icon}{title}</h2>
        {action}
      </div>
      <div ref={ref} className="flex max-h-[19rem] min-h-[9rem] flex-col gap-2 overflow-y-auto pr-1" aria-live="polite"
        onScroll={(e) => { const el = e.currentTarget; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40; }}>
        {items.length === 0 ? (
          <p className="m-auto max-w-[16rem] text-center text-sm text-[var(--kl-muted)]">{empty}</p>
        ) : items.map((t) => <Bubble key={`${title}-${t.id}`} entry={t} text={text(t)} />)}
      </div>
    </section>
  );
}

function Bubble({ entry, text }: { entry: TranscriptEntry; text: string }) {
  if (entry.who === 'system') {
    return <p className="mx-auto max-w-[90%] text-center text-xs text-[var(--kl-muted)]">{text}</p>;
  }
  const worker = entry.who === 'worker';
  return (
    <div className={`flex flex-col ${worker ? 'items-end' : 'items-start'}`}>
      <div className={`max-w-[88%] rounded-2xl px-3.5 py-2 text-sm leading-relaxed ${worker
        ? 'rounded-br-md bg-[var(--kl-accent)] text-white'
        : 'rounded-bl-md border border-[var(--kl-line)] bg-white text-[var(--kl-ink)]'}`}>
        {text}
      </div>
      <span className="mt-0.5 px-1 text-[10px] text-[var(--kl-muted)]">{worker ? 'Worker' : entry.who === 'caller' ? 'Unknown caller (not Kaam Line)' : 'Kaam Line'} · {entry.time}</span>
    </div>
  );
}
