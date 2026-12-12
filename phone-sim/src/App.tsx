import { useEffect } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { ExternalLink, Grip, Smartphone as SmartphoneIcon, Volume2, VolumeX } from 'lucide-react';
import logo from './assets/logo.svg';
import { Controls, lockedClass } from './components/Controls';
import { KeypadPhone } from './components/KeypadPhone';
import { Smartphone } from './components/Smartphone';
import { SpeechAnswer } from './components/SpeechAnswer';
import { Transcript } from './components/Transcript';
import { KAAMLINE_NUMBER, usePhoneStore } from './store/phoneStore';

const EMPLOYER_SITE = import.meta.env.VITE_EMPLOYER_URL ?? 'https://kaam-line.vercel.app';

/**
 * Three columns on a computer: the conversation on the left, the phone in the middle, the controls on the right.
 * On a phone or tablet: the phone first, then the controls, then the conversation.
 */
export function App() {
  const pollState = usePhoneStore((s) => s.pollState);

  useEffect(() => {
    pollState();
    const id = window.setInterval(pollState, 2000);
    return () => clearInterval(id);
  }, [pollState]);

  return (
    <div className="relative isolate min-h-screen overflow-x-clip">
      <div aria-hidden className="kl-wash fixed inset-0 -z-10" />
      <Header />
      <main className="mx-auto grid w-full max-w-[90rem] grid-cols-1 items-start gap-6 px-4 pt-2 pb-12 sm:px-8 xl:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] xl:gap-8">
        <div className="order-3 xl:order-1"><Transcript /></div>
        <div className="order-1 xl:order-2"><PhoneStage /></div>
        <div className="order-2 xl:order-3"><Controls /></div>
      </main>
    </div>
  );
}

function Header() {
  const backendOnline = usePhoneStore((s) => s.backendOnline);
  const soundEnabled = usePhoneStore((s) => s.soundEnabled);
  const setSoundEnabled = usePhoneStore((s) => s.setSoundEnabled);
  return (
    <header className="mx-auto flex max-w-[90rem] items-center justify-between gap-4 px-4 py-5 sm:px-8">
      <div className="flex items-center gap-4">
        <img src={logo} alt="Kaam Line" className="h-10 w-auto sm:h-12" />
        <span aria-hidden className="hidden h-8 w-px bg-[var(--kl-line)] sm:block" />
        <div className="hidden sm:block">
          <p className="font-display text-xl font-bold leading-none text-[var(--kl-accent)]">Phone simulator</p>
          <p className="mt-1 text-xs text-[var(--kl-muted)]">What a worker sees and hears. Call <span className="font-medium text-[var(--kl-accent)]">{KAAMLINE_NUMBER}</span> to start.</p>
        </div>
      </div>
      <div className="flex items-center gap-1 sm:gap-2">
        <span role="status" title={backendOnline ? 'Connected to Kaam Line' : 'Cannot reach Kaam Line'}
          className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs text-[var(--kl-muted)]">
          <span className={`h-2 w-2 rounded-full ${backendOnline ? 'bg-emerald-500' : 'bg-[var(--kl-coral)] animate-pulse'}`} />
          <span className="hidden sm:inline">{backendOnline ? 'Connected' : 'Offline'}</span>
        </span>
        <button type="button" onClick={() => setSoundEnabled(!soundEnabled)} aria-pressed={soundEnabled}
          aria-label={soundEnabled ? 'Mute the phone' : 'Turn the sound on'}
          className="grid h-10 w-10 cursor-pointer place-items-center rounded-full text-[var(--kl-accent)] transition hover:bg-[var(--kl-accent)]/8">
          {soundEnabled ? <Volume2 className="h-5 w-5" aria-hidden /> : <VolumeX className="h-5 w-5" aria-hidden />}
        </button>
        <a href={EMPLOYER_SITE} target="_blank" rel="noreferrer"
          className="hidden min-h-10 items-center gap-1.5 rounded-full border border-[var(--kl-accent)] px-4 text-sm font-medium text-[var(--kl-accent)] transition hover:bg-[var(--kl-accent)]/5 md:inline-flex">
          Employer website <ExternalLink className="h-3.5 w-3.5" aria-hidden />
        </a>
      </div>
    </header>
  );
}

/** The phone on a soft stage, with the keypad / smartphone switch docked on the stage's outer edge. */
function PhoneStage() {
  const mode = usePhoneStore((s) => s.mode);
  const setMode = usePhoneStore((s) => s.setMode);
  const inCall = usePhoneStore((s) => s.call.status !== 'idle');
  return (
    <section aria-label="Worker's phone" className="flex flex-col items-center">
      {/* On a phone the switch sits on the top edge of the stage; from tablets up, on its right edge. */}
      <div className="relative mt-6 rounded-[2.5rem] border border-[var(--kl-line)] bg-white/40 px-4 pt-10 pb-6 shadow-[0_30px_60px_-30px_rgba(120,40,30,0.45)] sm:mt-0 sm:px-12 sm:py-8">
        <div role="radiogroup" aria-label="Type of phone" inert={inCall}
          className={`${lockedClass(inCall)} absolute top-0 left-1/2 flex -translate-x-1/2 -translate-y-1/2 flex-row gap-1 rounded-full border border-[var(--kl-line)] bg-[var(--kl-paper)] p-1 shadow-[0_10px_24px_-12px_rgba(120,40,30,0.45)] sm:top-1/2 sm:right-0 sm:left-auto sm:translate-x-1/2 sm:flex-col`}>
          {([['keypad', 'Keypad phone', Grip], ['smartphone', 'Smartphone', SmartphoneIcon]] as const).map(([value, label, Icon]) => (
            <button key={value} type="button" role="radio" aria-checked={mode === value} aria-label={label} title={label}
              onClick={() => setMode(value)}
              className={`grid h-11 w-11 cursor-pointer place-items-center rounded-full transition ${mode === value
                ? 'bg-[var(--kl-accent)] text-white shadow-sm' : 'text-[var(--kl-muted)] hover:text-[var(--kl-accent)]'}`}>
              <Icon className="h-5 w-5" aria-hidden />
            </button>
          ))}
        </div>
        <AnimatePresence mode="wait">
          <motion.div key={mode} initial={{ opacity: 0, y: 8, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.98 }} transition={{ duration: 0.18 }}>
            {mode === 'keypad' ? <KeypadPhone /> : <Smartphone />}
          </motion.div>
        </AnimatePresence>
      </div>
      <SpeechAnswer />
    </section>
  );
}

export default App;
