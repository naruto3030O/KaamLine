import { useEffect, useRef, useState } from 'react';
import { Smartphone as SmartphoneIcon, Grip, Volume2, VolumeX, ShieldAlert, PhoneIncoming, Clock, Mic, Square, Trash2 } from 'lucide-react';
import { startMicRecording, type ActiveRecording } from '../audio/voice';
import { DEMO_SIMS, KAAMLINE_NUMBER, usePhoneStore } from '../store/phoneStore';

export function DemoPanel() {
  const [speechText, setSpeechText] = useState('');
  const [recording, setRecording] = useState(false);
  const recRef = useRef<ActiveRecording | null>(null);
  const logRef = useRef<HTMLDivElement | null>(null);
  const {
    mode,
    setMode,
    callMode,
    setCallMode,
    simPhone,
    setSimPhone,
    createNewSim,
    soundEnabled,
    setSoundEnabled,
    registered,
    backendOnline,
    call,
    dialed,
    transcript,
    addTranscript,
    clearTranscript,
    submitSpeechText,
    submitSpeechAudio,
    triggerFollowupsDemo,
    reminderDelaySec,
    setReminderDelaySec,
    triggerRemindersDemo,
    triggerScam,
  } = usePhoneStore();

  useEffect(() => {
    if (logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [transcript]);

  const toggleRecord = async () => {
    if (recording && recRef.current) {
      const res = await recRef.current.stop();
      recRef.current = null;
      setRecording(false);
      await submitSpeechAudio(res.blob, res.transcript || speechText);
      setSpeechText('');
      return;
    }
    try {
      setRecording(true);
      setSpeechText('');
      recRef.current = await startMicRecording(
        10,
        call.language,
        (live) => setSpeechText(live),
        async (res) => {
          recRef.current = null;
          setRecording(false);
          await submitSpeechAudio(res.blob, res.transcript);
          setSpeechText('');
        }
      );
    } catch (err) {
      setRecording(false);
      addTranscript('system', err instanceof Error ? err.message : 'Mic unavailable');
    }
  };

  return (
    <aside className="flex w-full max-w-sm flex-col gap-4 rounded-2xl border border-slate-800 bg-slate-900/75 p-5 shadow-xl">
      {/* Mode switch */}
      <div>
        <div className="mb-2 text-xs font-semibold tracking-wider text-slate-400 uppercase">
          Handset Mode
        </div>
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => setMode('keypad')}
            className={`flex items-center justify-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
              mode === 'keypad'
                ? 'bg-sky-500 text-slate-950 shadow-md'
                : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
            }`}
          >
            <Grip className="h-4 w-4" />
            Keypad phone
          </button>
          <button
            type="button"
            onClick={() => setMode('smartphone')}
            className={`flex items-center justify-center gap-2 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
              mode === 'smartphone'
                ? 'bg-sky-500 text-slate-950 shadow-md'
                : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
            }`}
          >
            <SmartphoneIcon className="h-4 w-4" />
            Smartphone
          </button>
        </div>
      </div>

      {/* Call Agent Mode */}
      <div>
        <div className="mb-1.5 text-xs font-semibold tracking-wider text-slate-400 uppercase">
          Call Agent
        </div>
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => setCallMode('ai')}
            className={`rounded-xl px-2.5 py-2 text-xs font-semibold transition ${
              callMode === 'ai'
                ? 'bg-emerald-500 text-slate-950 shadow-md'
                : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
            }`}
          >
            AI Voice (120B)
          </button>
          <button
            type="button"
            onClick={() => setCallMode('ivr')}
            className={`rounded-xl px-2.5 py-2 text-xs font-semibold transition ${
              callMode === 'ivr'
                ? 'bg-emerald-500 text-slate-950 shadow-md'
                : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
            }`}
          >
            Classic IVR (1/2)
          </button>
        </div>
      </div>

      {/* SIM Picker + Sound */}
      <div className="flex flex-col gap-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <label
              htmlFor="sim-picker"
              className="text-xs font-semibold tracking-wider text-slate-400 uppercase"
            >
              SIM Number
            </label>
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                registered
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-amber-500/15 text-amber-300'
              }`}
            >
              {registered ? 'Registered' : 'New'}
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                backendOnline
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-rose-500/20 text-rose-300'
              }`}
            >
              {backendOnline ? 'API OK' : 'Offline'}
            </span>
            <button
              type="button"
              onClick={() => setSoundEnabled(!soundEnabled)}
              className="flex items-center gap-1 rounded-lg bg-slate-800 px-2 py-1 text-xs text-slate-300 hover:bg-slate-700"
            >
              {soundEnabled ? <Volume2 className="h-3.5 w-3.5 text-emerald-400" /> : <VolumeX className="h-3.5 w-3.5 text-slate-500" />}
              {soundEnabled ? 'Sound on' : 'Muted'}
            </button>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <select
            id="sim-picker"
            value={simPhone}
            onChange={(e) => setSimPhone(e.target.value)}
            className="min-w-0 flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
          >
            {!DEMO_SIMS.some((s) => s.phone === simPhone) && (
              <option value={simPhone}>New Account ({simPhone}) — Unregistered</option>
            )}
            {DEMO_SIMS.map((sim) => (
              <option key={sim.phone} value={sim.phone}>
                {sim.label} ({sim.phone}) — {sim.note}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={createNewSim}
            className="shrink-0 rounded-xl bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400"
            title="Generate a fresh unregistered phone number"
          >
            + New
          </button>
        </div>
      </div>

      {/* Demo Actions */}
      <div>
        <div className="mb-2 text-xs font-semibold tracking-wider text-slate-400 uppercase">
          Demo Controls
        </div>
        <div className="grid grid-cols-3 gap-2">
          <button
            type="button"
            onClick={() => triggerScam('sms')}
            className="flex flex-col items-center gap-1 rounded-xl border border-amber-500/30 bg-amber-500/10 px-2 py-2 text-[11px] font-medium text-amber-200 transition hover:bg-amber-500/20"
          >
            <ShieldAlert className="h-4 w-4 text-amber-400" />
            Send scam SMS
          </button>
          <button
            type="button"
            onClick={() => triggerScam('call')}
            className="flex flex-col items-center gap-1 rounded-xl border border-rose-500/30 bg-rose-500/10 px-2 py-2 text-[11px] font-medium text-rose-200 transition hover:bg-rose-500/20"
          >
            <PhoneIncoming className="h-4 w-4 text-rose-400" />
            Scam call
          </button>
          <button
            type="button"
            onClick={triggerFollowupsDemo}
            className="flex flex-col items-center gap-1 rounded-xl border border-sky-500/30 bg-sky-500/10 px-2 py-2 text-[11px] font-medium text-sky-200 transition hover:bg-sky-500/20"
          >
            <Clock className="h-4 w-4 text-sky-400" />
            Run follow-ups
          </button>
        </div>
        <div className="mt-2 flex items-center gap-2">
          <select
            aria-label="Reminder time"
            value={reminderDelaySec}
            onChange={(e) => setReminderDelaySec(Number(e.target.value))}
            className="min-w-0 flex-1 rounded-xl border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value={10}>Reminder: 10 sec (Demo)</option>
            <option value={30}>Reminder: 30 sec</option>
            <option value={60}>Reminder: 1 min</option>
            <option value={300}>Reminder: 5 min</option>
          </select>
          <button
            type="button"
            onClick={() => triggerRemindersDemo(true)}
            className="shrink-0 rounded-xl border border-emerald-500/30 bg-emerald-500/15 px-3 py-1.5 text-xs font-semibold text-emerald-200 transition hover:bg-emerald-500/25"
          >
            Reminder Call
          </button>
        </div>
      </div>

      {/* Live state & transcript */}
      <div className="flex flex-col gap-2">
        {call.status === 'active' && !call.ended && call.expect === 'speech' && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!speechText.trim()) return;
              submitSpeechText(speechText);
              setSpeechText('');
            }}
            className="flex flex-col gap-1.5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3"
          >
            <label
              htmlFor="mock-speech-input"
              className="flex items-center justify-between text-xs font-semibold text-amber-200"
            >
              <span className="flex items-center gap-1.5">
                <Mic className="h-3.5 w-3.5 text-amber-400" />
                Voice / Text Answer
              </span>
              {recording && (
                <span className="animate-pulse text-[11px] font-medium text-rose-300">
                  ● Listening… click Stop
                </span>
              )}
            </label>
            <div className="flex gap-1.5">
              <input
                id="mock-speech-input"
                type="text"
                value={speechText}
                onChange={(e) => setSpeechText(e.target.value)}
                placeholder={recording ? 'Listening… click Stop when done' : 'Click Mic to speak or type…'}
                className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
              />
              <button
                type="submit"
                className="rounded-lg bg-amber-400 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-300"
              >
                Speak
              </button>
              <button
                type="button"
                onClick={toggleRecord}
                aria-label={recording ? 'Stop recording' : 'Record microphone'}
                className={`flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold ${
                  recording
                    ? 'animate-pulse bg-red-600 text-white'
                    : 'bg-slate-800 text-amber-200 hover:bg-slate-700'
                }`}
              >
                {recording ? <Square className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                {recording ? 'Stop' : 'Mic'}
              </button>
            </div>
          </form>
        )}

        <div className="flex items-center justify-between text-xs">
          <span className="font-semibold tracking-wider text-slate-400 uppercase">
            Live Transcript
          </span>
          <div className="flex items-center gap-1.5">
            <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-sky-300">
              step: {call.step}
            </span>
            <button
              type="button"
              onClick={clearTranscript}
              aria-label="Clear transcript"
              className="rounded-md bg-slate-800 p-1 text-slate-400 hover:bg-slate-700 hover:text-white"
            >
              <Trash2 className="h-3 w-3" />
            </button>
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-950/80 px-3 py-2 text-xs text-slate-400">
          <div>
            Dialed: <span className="font-mono text-white">{dialed || '—'}</span>
          </div>
          <div className="mt-0.5 text-[11px] text-slate-500">
            Kaam Line number: <span className="font-mono text-slate-300">{KAAMLINE_NUMBER}</span>
          </div>
        </div>
        <div
          ref={logRef}
          className="max-h-48 space-y-1.5 overflow-y-auto rounded-xl border border-slate-800 bg-slate-950/90 p-3 text-xs"
        >
          {transcript.map((item) => (
            <div key={item.id} className="leading-relaxed">
              <span className="mr-1.5 font-mono text-[10px] text-slate-500">{item.time}</span>
              <span
                className={
                  item.who === 'agent'
                    ? 'text-sky-300'
                    : item.who === 'worker'
                      ? 'text-emerald-300'
                      : 'text-slate-300'
                }
              >
                {item.text}
              </span>
            </div>
          ))}
        </div>
      </div>
    </aside>
  );
}
