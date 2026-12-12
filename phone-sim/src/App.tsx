import { useEffect } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { PhoneCall } from 'lucide-react';
import { DemoPanel } from './components/DemoPanel';
import { KeypadPhone } from './components/KeypadPhone';
import { Smartphone } from './components/Smartphone';
import { KAAMLINE_NUMBER, usePhoneStore } from './store/phoneStore';

export function App() {
  const mode = usePhoneStore((s) => s.mode);
  const backendOnline = usePhoneStore((s) => s.backendOnline);
  const pollState = usePhoneStore((s) => s.pollState);

  useEffect(() => {
    pollState();
    const id = window.setInterval(pollState, 2000);
    return () => clearInterval(id);
  }, [pollState]);

  return (
    <div className="studio-grid-bg min-h-screen text-[#0F172A]">
      <header className="sticky top-0 z-20 border-b border-[#E4E7EB] bg-white/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#1E3A5F] text-white shadow-sm">
              <PhoneCall className="h-4 w-4" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-[#0F172A] sm:text-lg">
                Kaam Line
              </h1>
              <p className="text-[11px] font-medium text-[#475569]">
                Voice &amp; SMS Helpline Simulator
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden items-center gap-1.5 rounded-lg border border-[#E4E7EB] bg-[#F1F3F5] px-2.5 py-1 font-mono text-xs font-semibold text-[#1E3A5F] sm:inline-flex">
              Dial {KAAMLINE_NUMBER}
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ${
                backendOnline
                  ? 'bg-emerald-50 text-[#059669] ring-1 ring-emerald-200'
                  : 'bg-red-50 text-[#DC2626] ring-1 ring-red-200'
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  backendOnline ? 'bg-[#059669]' : 'bg-[#DC2626]'
                }`}
              />
              {backendOnline ? 'API Connected' : 'API Offline'}
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto grid w-full max-w-6xl grid-cols-1 items-start gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[minmax(320px,420px)_1fr] lg:py-8">
        <section
          aria-label="Phone device simulator"
          className="flex flex-col items-center justify-center rounded-2xl border border-[#E4E7EB] bg-white p-6 shadow-sm"
        >
          <AnimatePresence mode="wait">
            {mode === 'keypad' ? (
              <motion.div
                key="keypad"
                initial={{ opacity: 0, y: 8, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -8, scale: 0.98 }}
                transition={{ duration: 0.18 }}
              >
                <KeypadPhone />
              </motion.div>
            ) : (
              <motion.div
                key="smartphone"
                initial={{ opacity: 0, y: 8, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -8, scale: 0.98 }}
                transition={{ duration: 0.18 }}
              >
                <Smartphone />
              </motion.div>
            )}
          </AnimatePresence>
        </section>

        <DemoPanel />
      </main>
    </div>
  );
}

export default App;
