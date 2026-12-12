import { useEffect, useRef, useState } from 'react';
import { Smartphone as SmartphoneIcon, Grip, Languages, Volume2, VolumeX, ShieldAlert, PhoneIncoming, Clock, Mic, Square, Trash2 } from 'lucide-react';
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
    <aside className="flex w-full flex-col gap-5 rounded-2xl border border-[#E4E7EB] bg-white p-5 shadow-sm sm:p-6">
      {/* Mode & Call Agent Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div>
          <div className="mb-2 text-[11px] font-semibold tracking-wider text-[#475569] uppercase">
            Handset Mode
          </div>
          <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-[#F1F3F5] p-1">
            <button
              type="button"
              onClick={() => setMode('keypad')}
              className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-all duration-150 ${
                mode === 'keypad'
                  ? 'bg-[#1E3A5F] text-white shadow-sm'
                  : 'text-[#475569] hover:text-[#0F172A]'
              }`}
            >
              <Grip className="h-3.5 w-3.5" />
              Keypad
            </button>
            <button
              type="button"
              onClick={() => setMode('smartphone')}
              className={`flex cursor-pointer items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-all duration-150 ${
                mode === 'smartphone'
                  ? 'bg-[#1E3A5F] text-white shadow-sm'
                  : 'text-[#475569] hover:text-[#0F172A]'
              }`}
            >
              <SmartphoneIcon className="h-3.5 w-3.5" />
              Smartphone
            </button>
          </div>
        </div>

        <div>
          <div className="mb-2 text-[11px] font-semibold tracking-wider text-[#475569] uppercase">
            Call Agent
          </div>
          <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-[#F1F3F5] p-1">
            <button
              type="button"
              onClick={() => setCallMode('ai')}
              className={`cursor-pointer rounded-lg px-2.5 py-2 text-xs font-semibold transition-all duration-150 ${
                callMode === 'ai'
                  ? 'bg-[#2563EB] text-white shadow-sm'
                  : 'text-[#475569] hover:text-[#0F172A]'
              }`}
            >
              AI Voice (120B)
            </button>
            <button
              type="button"
              onClick={() => setCallMode('ivr')}
              className={`cursor-pointer rounded-lg px-2.5 py-2 text-xs font-semibold transition-all duration-150 ${
                callMode === 'ivr'
                  ? 'bg-[#2563EB] text-white shadow-sm'
                  : 'text-[#475569] hover:text-[#0F172A]'
              }`}
            >
              Classic IVR
            </button>
          </div>
        </div>
      </div>

      {/* SIM Picker + Sound */}
      <div className="flex flex-col gap-2 border-t border-[#E4E7EB] pt-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <label
              htmlFor="sim-picker"
              className="text-[11px] font-semibold tracking-wider text-[#475569] uppercase"
            >
              SIM Account
            </label>
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                registered
                  ? 'bg-emerald-50 text-[#059669] ring-1 ring-emerald-200'
                  : 'bg-amber-50 text-amber-700 ring-1 ring-amber-200'
              }`}
            >
              {registered ? 'Registered' : 'New'}
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                backendOnline
                  ? 'bg-emerald-50 text-[#059669]'
                  : 'bg-red-50 text-[#DC2626]'
              }`}
            >
              {backendOnline ? 'API OK' : 'Offline'}
            </span>
            <button
              type="button"
              onClick={() => setSoundEnabled(!soundEnabled)}
              className="flex cursor-pointer items-center gap-1 rounded-lg border border-[#E4E7EB] bg-[#F8FAFC] px-2.5 py-1 text-xs font-medium text-[#0F172A] transition hover:bg-[#F1F3F5]"
            >
              {soundEnabled ? <Volume2 className="h-3.5 w-3.5 text-[#059669]" /> : <VolumeX className="h-3.5 w-3.5 text-[#475569]" />}
              {soundEnabled ? 'Sound on' : 'Muted'}
            </button>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <select
            id="sim-picker"
            value={simPhone}
            onChange={(e) => setSimPhone(e.target.value)}
            className="min-w-0 flex-1 cursor-pointer rounded-xl border border-[#E4E7EB] bg-[#F8FAFC] px-3 py-2 text-sm font-medium text-[#0F172A]"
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
            className="shrink-0 cursor-pointer rounded-xl bg-[#059669] px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700"
            title="Generate a fresh unregistered phone number"
          >
            + New
          </button>
        </div>
      </div>

      {/* Demo Actions */}
      <div className="border-t border-[#E4E7EB] pt-4">
        <div className="mb-2.5 text-[11px] font-semibold tracking-wider text-[#475569] uppercase">
          Demo &amp; Reminder Controls
        </div>
        <div className="grid grid-cols-3 gap-2">
          <button
            type="button"
            onClick={() => triggerScam('sms')}
            className="flex cursor-pointer flex-col items-center gap-1 rounded-xl border border-amber-200 bg-amber-50/70 px-2 py-2.5 text-[11px] font-semibold text-amber-800 transition hover:bg-amber-100"
          >
            <ShieldAlert className="h-4 w-4 text-amber-600" />
            Send scam SMS
          </button>
          <button
            type="button"
            onClick={() => triggerScam('call')}
            className="flex cursor-pointer flex-col items-center gap-1 rounded-xl border border-red-200 bg-red-50/70 px-2 py-2.5 text-[11px] font-semibold text-[#DC2626] transition hover:bg-red-100"
          >
            <PhoneIncoming className="h-4 w-4 text-[#DC2626]" />
            Scam call
          </button>
          <button
            type="button"
            onClick={triggerFollowupsDemo}
            className="flex cursor-pointer flex-col items-center gap-1 rounded-xl border border-blue-200 bg-blue-50/70 px-2 py-2.5 text-[11px] font-semibold text-[#2563EB] transition hover:bg-blue-100"
          >
            <Clock className="h-4 w-4 text-[#2563EB]" />
            Run follow-ups
          </button>
        </div>
        <div className="mt-2.5 flex items-center gap-2">
          <select
            aria-label="Reminder time"
            value={reminderDelaySec}
            onChange={(e) => setReminderDelaySec(Number(e.target.value))}
            className="min-w-0 flex-1 cursor-pointer rounded-xl border border-[#E4E7EB] bg-[#F8FAFC] px-3 py-2 text-xs font-medium text-[#0F172A]"
          >
            <option value={10}>Reminder: 10 sec (Demo)</option>
            <option value={30}>Reminder: 30 sec</option>
            <option value={60}>Reminder: 1 min</option>
            <option value={300}>Reminder: 5 min</option>
          </select>
          <button
            type="button"
            onClick={() => triggerRemindersDemo(true)}
            className="shrink-0 cursor-pointer rounded-xl bg-[#1E3A5F] px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-[#162d4a]"
          >
            Reminder Call
          </button>
        </div>
      </div>

      {/* Live state & transcript */}
      <div className="flex flex-col gap-2.5 border-t border-[#E4E7EB] pt-4">
        {call.status === 'active' && !call.ended && call.expect === 'speech' && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!speechText.trim()) return;
              submitSpeechText(speechText);
              setSpeechText('');
            }}
            className="flex flex-col gap-2 rounded-xl border border-blue-200 bg-blue-50/60 p-3"
          >
            <label
              htmlFor="mock-speech-input"
              className="flex items-center justify-between text-xs font-semibold text-[#1E3A5F]"
            >
              <span className="flex items-center gap-1.5">
                <Mic className="h-3.5 w-3.5 text-[#2563EB]" />
                Voice / Text Answer
              </span>
              {recording && (
                <span className="animate-pulse text-[11px] font-semibold text-[#DC2626]">
                  Listening… click Stop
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
                className="flex-1 rounded-lg border border-[#E4E7EB] bg-white px-3 py-1.5 text-xs text-[#0F172A] placeholder:text-[#475569]/60"
              />
              <button
                type="submit"
                className="cursor-pointer rounded-lg bg-[#1E3A5F] px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-[#162d4a]"
              >
                Send
              </button>
              <button
                type="button"
                onClick={toggleRecord}
                aria-label={recording ? 'Stop recording' : 'Record microphone'}
                className={`flex cursor-pointer items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  recording
                    ? 'animate-pulse bg-[#DC2626] text-white'
                    : 'bg-[#059669] text-white hover:bg-emerald-700'
                }`}
              >
                {recording ? <Square className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                {recording ? 'Stop' : 'Mic'}
              </button>
            </div>
          </form>
        )}

        <div className="flex items-center justify-between text-xs">
          <span className="text-[11px] font-semibold tracking-wider text-[#475569] uppercase">
            Live Transcript
          </span>
          <div className="flex items-center gap-1.5">
            <span className="rounded-md bg-[#F1F3F5] px-2 py-0.5 font-mono text-[11px] font-medium text-[#1E3A5F]">
              step: {call.step}
            </span>
            <button
              type="button"
              onClick={clearTranscript}
              aria-label="Clear transcript"
              className="cursor-pointer rounded-md border border-[#E4E7EB] bg-[#F8FAFC] p-1 text-[#475569] transition hover:bg-[#F1F3F5] hover:text-[#0F172A]"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
        <div className="flex items-center justify-between rounded-xl border border-[#E4E7EB] bg-[#F8FAFC] px-3 py-2 text-xs text-[#475569]">
          <div>
            Dialed: <span className="font-mono font-semibold text-[#0F172A]">{dialed || '—'}</span>
          </div>
          <div className="text-[11px]">
            Kaam Line: <span className="font-mono font-semibold text-[#1E3A5F]">{KAAMLINE_NUMBER}</span>
          </div>
        </div>
        <div
          ref={logRef}
          className="max-h-52 space-y-2 overflow-y-auto rounded-xl border border-[#E4E7EB] bg-[#F8FAFC] p-3 text-xs"
        >
          {transcript.map((item) => (
            <div key={item.id} className="leading-relaxed">
              <span className="mr-2 font-mono text-[10px] text-[#475569]">{item.time}</span>
              <span
                className={
                  item.who === 'agent'
                    ? 'font-medium text-[#1E3A5F]'
                    : item.who === 'worker'
                      ? 'font-semibold text-[#059669]'
                      : 'text-[#475569]'
                }
              >
                {item.text}
              </span>
            </div>
          ))}
        </div>

        {/* English Transcription */}
        <div className="mt-1 flex items-center justify-between text-xs">
          <span className="flex items-center gap-1.5 text-[11px] font-semibold tracking-wider text-[#475569] uppercase">
            <Languages className="h-3.5 w-3.5 text-[#2563EB]" />
            English Transcription
          </span>
        </div>
        <div className="max-h-44 space-y-2 overflow-y-auto rounded-xl border border-[#E4E7EB] bg-[#F8FAFC] p-3 text-xs">
          {transcript.filter((item) => item.who !== 'system').length === 0 ? (
            <div className="text-[11px] text-[#475569]">
              English translation of the call conversation will appear here.
            </div>
          ) : (
            transcript
              .filter((item) => item.who !== 'system')
              .map((item) => (
                <div key={`${item.id}-en`} className="leading-relaxed">
                  <span className="mr-1.5 font-mono text-[10px] text-[#475569]">{item.time}</span>
                  <span
                    className={`mr-1.5 font-semibold ${
                      item.who === 'agent' ? 'text-[#2563EB]' : 'text-[#059669]'
                    }`}
                  >
                    {item.who === 'agent' ? 'AI:' : 'Worker:'}
                  </span>
                  <span className="text-[#0F172A]">
                    {item.englishText || item.text}
                  </span>
                </div>
              ))
          )}
        </div>
      </div>
    </aside>
  );
}
