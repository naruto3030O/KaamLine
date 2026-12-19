import { BellRing, Clock, Landmark, PhoneIncoming, Plus, ShieldAlert } from 'lucide-react';
import { DEMO_SIMS, usePhoneStore } from '../store/phoneStore';
import { ThemedSelect } from './ThemedSelect';

/** While a call rings or is on, the things that would break it fade out and cannot be used. */
export const lockedClass = (locked: boolean) =>
  `transition-opacity duration-300 motion-reduce:transition-none ${locked ? 'pointer-events-none opacity-25 select-none' : ''}`;

/** Right column: who is holding the phone, who answers the call, and scenes to show the jury. */
export function Controls() {
  const {
    call, simPhone, setSimPhone, createNewSim, registered,
    triggerFollowupsDemo, reminderDelaySec, setReminderDelaySec, triggerRemindersDemo, triggerScam, sendScheme,
  } = usePhoneStore();
  const youth = DEMO_SIMS.filter((s) => s.youth);
  const others = DEMO_SIMS.filter((s) => !s.youth);
  const known = DEMO_SIMS.some((s) => s.phone === simPhone);
  const inCall = call.status !== 'idle';
  const toOption = (s: (typeof DEMO_SIMS)[number]) => ({ value: s.phone, label: s.label, hint: s.note });

  return (
    <div className="flex flex-col gap-5">
      <section className={`kl-card p-5 ${lockedClass(inCall)}`} aria-labelledby="who-title" inert={inCall}>
        <div className="mb-2 flex items-center justify-between">
          <h2 id="who-title" className="kl-label">Who is holding the phone</h2>
          <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${registered
            ? 'border-emerald-600/30 text-emerald-700' : 'border-[var(--kl-coral)] text-[var(--kl-accent)]'}`}>
            {registered ? 'Registered' : 'Not registered yet'}
          </span>
        </div>
        <div className="flex gap-2">
          <ThemedSelect id="sim-picker" ariaLabel="Who is holding the phone" value={simPhone} onChange={setSimPhone} groups={[
            ...(!known ? [{ options: [{ value: simPhone, label: 'New number', hint: simPhone }] }] : []),
            { label: 'Young first-job seekers', options: youth.map(toOption) },
            { label: 'Other workers', options: others.map(toOption) },
          ]} />
          <button type="button" onClick={createNewSim} title="A fresh number that has never called Kaam Line"
            className="inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1 rounded-xl border border-[var(--kl-accent)]/40 px-3 text-sm font-medium text-[var(--kl-accent)] transition hover:border-[var(--kl-accent)] hover:bg-[var(--kl-accent)]/5">
            <Plus className="h-4 w-4" aria-hidden /> New
          </button>
        </div>
      </section>


      <section className="kl-card p-5" aria-labelledby="scenes-title">
        <h2 id="scenes-title" className="kl-label mb-1">Show a scene</h2>
        <ul className="divide-y divide-[var(--kl-line)]">
          <Scene icon={<ShieldAlert className="h-4 w-4" aria-hidden />} title="A scam SMS arrives" note="Kaam Line warns the worker" onClick={() => triggerScam('sms')} />
          <Scene icon={<PhoneIncoming className="h-4 w-4" aria-hidden />} title="A scam call rings" note="Someone pretends to be Kaam Line" onClick={() => triggerScam('call')} />
          <Scene icon={<Landmark className="h-4 w-4" aria-hidden />} title="Government scheme SMS" note="Chosen for the worker's type of work" onClick={sendScheme} />
          <Scene icon={<Clock className="h-4 w-4" aria-hidden />} title="Follow-up calls" note="“Were you paid properly?”" onClick={triggerFollowupsDemo} />
          <li className="flex items-center gap-3 py-3">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-[var(--kl-line)] text-[var(--kl-accent)]"><BellRing className="h-4 w-4" aria-hidden /></span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium">Reminder call <span className="font-normal text-[var(--kl-muted)]">(job or scheme SMS left unanswered)</span></p>
              <ThemedSelect variant="inline" ariaLabel="When the reminder rings" value={String(reminderDelaySec)}
                onChange={(v) => setReminderDelaySec(Number(v))} groups={[{ options: [
                  { value: '3600', label: 'rings after 1 hour without a reply' },
                  { value: '60', label: 'rings after 1 minute without a reply' },
                  { value: '10', label: 'rings after 10 seconds without a reply' },
                ] }]} />
            </div>
            <PlayButton onClick={() => triggerRemindersDemo(true)} label="Ring the reminder call now" text="Ring now" />
          </li>
        </ul>
      </section>
    </div>
  );
}

function Scene({ icon, title, note, onClick }: { icon: React.ReactNode; title: string; note: string; onClick: () => void }) {
  return (
    <li className="flex items-center gap-3 py-3">
      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-[var(--kl-line)] text-[var(--kl-accent)]">{icon}</span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium">{title}</p>
        <p className="text-xs text-[var(--kl-muted)]">{note}</p>
      </div>
      <PlayButton onClick={onClick} label={title} />
    </li>
  );
}

function PlayButton({ onClick, label, text = 'Start' }: { onClick: () => void; label: string; text?: string }) {
  return (
    <button type="button" onClick={onClick} aria-label={label}
      className="min-h-9 shrink-0 cursor-pointer rounded-full border border-[var(--kl-accent)] px-4 text-xs font-medium text-[var(--kl-accent)] transition hover:bg-[var(--kl-accent)] hover:text-white">
      {text}
    </button>
  );
}
