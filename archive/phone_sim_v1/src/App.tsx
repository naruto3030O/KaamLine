import { useEffect } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { DemoPanel } from './components/DemoPanel';
import { KeypadPhone } from './components/KeypadPhone';
import { Smartphone } from './components/Smartphone';
import { usePhoneStore } from './store/phoneStore';

export function App() {
  const mode = usePhoneStore((s) => s.mode);
  const pollState = usePhoneStore((s) => s.pollState);

  useEffect(() => {
    pollState();
    const id = window.setInterval(pollState, 2000);
    return () => clearInterval(id);
  }, [pollState]);

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[radial-gradient(circle_at_top,#172554_0%,#020617_60%)] px-4 py-8 text-slate-100">
      <header className="mb-6 text-center">
        <h1 className="text-xl font-bold tracking-tight text-white">Kaam Line — Phone Simulator</h1>
        <p className="mt-1 text-xs text-slate-400">
          Works on any phone · Keyboard &amp; mouse supported · Shared state across modes
        </p>
      </header>

      <main className="flex w-full max-w-4xl flex-col items-center justify-center gap-8 lg:flex-row lg:items-start">
        <div className="flex min-w-[300px] items-center justify-center">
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
        </div>

        <DemoPanel />
      </main>
    </div>
  );
}

export default App;
