import { BellRing, Clock, PhoneIncoming, Plus, ShieldAlert } from 'lucide-react';
import { DEMO_SIMS, usePhoneStore } from '../store/phoneStore';

/** Right column: who is holding the phone, who answers the call, and scenes to show the jury. */
export function Controls() {
  const {
    callMode, setCallMode, simPhone, setSimPhone, createNewSim, registered,
    triggerFollowupsDemo, reminderDelaySec, setReminderDelaySec, triggerRemindersDemo, triggerScam,
  } = usePhoneStore();
  const youth = DEMO_SIMS.filter((s) => s.youth);
  const others = DEMO_SIMS.filter((s) => !s.youth && s.label !== 'New Worker');
  const fresh = DEMO_SIMS.filter((s) => s.label === 'New Worker');
  const known = DEMO_SIMS.some((s) => s.phone === simPhone);

  return (
    <div className="flex flex-col gap-5">
      <section className="kl-card p-5" aria-labelledby="who-title">
        <div className="mb-2 flex items-center justify-between">
          <label id="who-title" htmlFor="sim-picker" className="kl-label">Who is holding the phone</label>
          <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${registered
            ? 'border-emerald-600/30 text-emerald-700' : 'border-[var(--kl-coral)] text-[var(--kl-accent)]'}`}>
            {registered ? 'Registered' : 'Not registered yet'}
          </span>
        </div>
        <div className="flex gap-2">
          <select id="sim-picker" value={simPhone} onChange={(e) => setSimPhone(e.target.value)}
            className="min-h-11 min-w-0 flex-1 cursor-pointer rounded-xl border border-[var(--kl-accent)]/40 bg-transparent px-3 text-sm text-[var(--kl-ink)] hover:border-[var(--kl-accent)]">
            {!known && <option value={simPhone}>New number {simPhone}</option>}
            <optgroup label="Young first-job seekers">
              {youth.map((s) => <option key={s.phone} value={s.phone}>{s.label}: {s.note}</option>)}
            </optgroup>
            <optgroup label="Other workers">
              {others.map((s) => <option key={s.phone} value={s.phone}>{s.label}: {s.note}</option>)}
            </optgroup>
            <optgroup label="Someone new">
              {fresh.map((s) => <option key={s.phone} value={s.phone}>{s.label} ({s.phone})</option>)}
            </optgroup>
          </select>
          <button type="button" onClick={createNewSim} title="A fresh number that has never called Kaam Line"
            className="inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1 rounded-xl border border-[var(--kl-accent)]/40 px-3 text-sm font-medium text-[var(--kl-accent)] transition hover:border-[var(--kl-accent)] hover:bg-[var(--kl-accent)]/5">
            <Plus className="h-4 w-4" aria-hidden /> New
          </button>
        </div>
      </section>

      <section className="kl-card p-5" aria-labelledby="agent-title">
        <h2 id="agent-title" className="kl-label mb-2">Who answers the call</h2>
        <div role="radiogroup" aria-labelledby="agent-title" className="grid grid-cols-2 gap-1 rounded-full border border-[var(--kl-line)] p-1">
          {([['ai', 'AI voice'], ['ivr', 'Keypad menu']] as const).map(([value, label]) => (
            <button key={value} type="button" role="radio" aria-checked={callMode === value} onClick={() => setCallMode(value)}
              className={`min-h-10 cursor-pointer rounded-full text-sm font-medium transition ${callMode === value
                ? 'bg-[var(--kl-accent)] text-white shadow-sm' : 'text-[var(--kl-muted)] hover:text-[var(--kl-accent)]'}`}>
              {label}
            </button>
          ))}
        </div>
        <p className="mt-2 text-xs text-[var(--kl-muted)]">
          {callMode === 'ai' ? 'The worker just speaks; the AI understands any Indian language.' : 'The worker presses numbers, like an old helpline.'}
        </p>
      </section>

      <section className="kl-card p-5" aria-labelledby="scenes-title">
        <h2 id="scenes-title" className="kl-label mb-1">Show a scene</h2>
        <ul className="divide-y divide-[var(--kl-line)]">
          <Scene icon={<ShieldAlert className="h-4 w-4" aria-hidden />} title="A scam SMS arrives" note="Kaam Line warns the worker" onClick={() => triggerScam('sms')} />
          <Scene icon={<PhoneIncoming className="h-4 w-4" aria-hidden />} title="A scam call rings" note="How the worker is protected" onClick={() => triggerScam('call')} />
          <Scene icon={<Clock className="h-4 w-4" aria-hidden />} title="Follow-up calls" note="“Were you paid properly?”" onClick={triggerFollowupsDemo} />
          <li className="flex items-center gap-3 py-3">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-[var(--kl-line)] text-[var(--kl-accent)]"><BellRing className="h-4 w-4" aria-hidden /></span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium">Reminder call</p>
              <select aria-label="When the reminder rings" value={reminderDelaySec} onChange={(e) => setReminderDelaySec(Number(e.target.value))}
                className="mt-0.5 cursor-pointer bg-transparent text-xs text-[var(--kl-muted)] underline decoration-dotted underline-offset-2">
                <option value={10}>rings in 10 seconds</option>
                <option value={30}>rings in 30 seconds</option>
                <option value={60}>rings in 1 minute</option>
                <option value={300}>rings in 5 minutes</option>
              </select>
            </div>
            <PlayButton onClick={() => triggerRemindersDemo(true)} label="Start the reminder call" />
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

function PlayButton({ onClick, label }: { onClick: () => void; label: string }) {
  return (
    <button type="button" onClick={onClick} aria-label={label}
      className="min-h-9 shrink-0 cursor-pointer rounded-full border border-[var(--kl-accent)] px-4 text-xs font-medium text-[var(--kl-accent)] transition hover:bg-[var(--kl-accent)] hover:text-white">
      Start
    </button>
  );
}
