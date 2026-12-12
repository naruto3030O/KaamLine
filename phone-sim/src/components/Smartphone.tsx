import { useEffect, useRef, useState } from 'react';
import { Phone, PhoneOff, MessageSquare, Delete, ArrowLeft, Wifi, BatteryFull, Send, Mic, Square } from 'lucide-react';
import wallpaper from '../assets/wallpaper/smartphone.webp';
import { startMicRecording, type ActiveRecording } from '../audio/voice';
import { KAAMLINE_NUMBER, useCall, useMessages, usePhoneStore } from '../store/phoneStore';

const SMART_KEYS = [
  { digit: '1', sub: '' },
  { digit: '2', sub: 'ABC' },
  { digit: '3', sub: 'DEF' },
  { digit: '4', sub: 'GHI' },
  { digit: '5', sub: 'JKL' },
  { digit: '6', sub: 'MNO' },
  { digit: '7', sub: 'PQRS' },
  { digit: '8', sub: 'TUV' },
  { digit: '9', sub: 'WXYZ' },
  { digit: '*', sub: '' },
  { digit: '0', sub: '+' },
  { digit: '#', sub: '' },
];

export function Smartphone() {
  const { smartApp, openSmartApp, addTranscript } = usePhoneStore();
  const { call, dialed, pressDigit, backspaceDialed, pressCall, pressEnd, submitSpeechText, submitSpeechAudio } = useCall();
  const { messages, messagesLoading, unreadCount, simPhone, sendSmsReply } = useMessages();
  const [draft, setDraft] = useState('');
  const [speechDraft, setSpeechDraft] = useState('');
  const [recording, setRecording] = useState(false);
  const recRef = useRef<ActiveRecording | null>(null);
  const [showInCallKeypad, setShowInCallKeypad] = useState(false);

  const toggleRecord = async () => {
    if (recording && recRef.current) {
      const res = await recRef.current.stop();
      recRef.current = null;
      setRecording(false);
      await submitSpeechAudio(res.blob, res.transcript || speechDraft);
      setSpeechDraft('');
      return;
    }
    try {
      setRecording(true);
      setSpeechDraft('');
      recRef.current = await startMicRecording(
        10,
        call.language,
        (live) => setSpeechDraft(live),
        async (res) => {
          recRef.current = null;
          setRecording(false);
          await submitSpeechAudio(res.blob, res.transcript);
          setSpeechDraft('');
        }
      );
    } catch (err) {
      setRecording(false);
      addTranscript('system', err instanceof Error ? err.message : 'Mic unavailable');
    }
  };
  const [clock, setClock] = useState(() =>
    new Date().toLocaleTimeString('en-IN', {
      timeZone: 'Asia/Kolkata',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    })
  );

  useEffect(() => {
    const id = window.setInterval(() => {
      setClock(
        new Date().toLocaleTimeString('en-IN', {
          timeZone: 'Asia/Kolkata',
          hour: '2-digit',
          minute: '2-digit',
          hour12: false,
        })
      );
    }, 15000);
    return () => clearInterval(id);
  }, []);

  // Keyboard support in Smartphone mode
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === 'INPUT' || target.tagName === 'SELECT' || target.tagName === 'TEXTAREA')) {
        return;
      }
      if (/^[0-9*#]$/.test(e.key)) {
        e.preventDefault();
        if (smartApp === 'home') openSmartApp('phone');
        pressDigit(e.key);
      } else if (e.key === 'Backspace') {
        e.preventDefault();
        backspaceDialed();
      } else if (e.key === 'Enter') {
        e.preventDefault();
        pressCall();
      } else if (e.key === 'Escape') {
        e.preventDefault();
        pressEnd();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [backspaceDialed, openSmartApp, pressCall, pressDigit, pressEnd, smartApp]);

  return (
    <div
      className="relative mx-auto flex h-[590px] w-[295px] flex-col overflow-hidden rounded-[44px] border-[4px] border-slate-700 bg-slate-950 shadow-[0_24px_60px_rgba(0,0,0,0.7),inset_0_0_0_2px_rgba(255,255,255,0.06)]"
      aria-label="KaamPhone smartphone"
    >
      {/* Status bar */}
      <div className="flex items-center justify-between bg-slate-900/90 px-5 pt-3 pb-2 text-[11px] font-medium text-slate-200">
        <span className="tabular-nums">{clock}</span>
        <div className="h-3.5 w-16 rounded-full bg-black ring-1 ring-slate-800" />
        <div className="flex items-center gap-1.5 text-slate-300">
          <Wifi className="h-3.5 w-3.5 text-emerald-400" />
          <BatteryFull className="h-4 w-4 text-emerald-400" />
        </div>
      </div>

      {/* Main screen */}
      <div className="flex flex-1 flex-col overflow-hidden bg-gradient-to-b from-slate-900 via-slate-950 to-slate-950 bg-cover bg-center"
        style={call.status === 'idle' && smartApp === 'home'
          ? { backgroundImage: `linear-gradient(to top, rgba(0,0,0,.75), transparent 38%), url(${wallpaper})` } : undefined}>
        {call.status !== 'idle' ? (
          <div className="flex flex-1 flex-col justify-between px-5 py-6 text-center">
            <div>
              <div className="text-xs font-semibold tracking-wider text-emerald-400 uppercase">
                {call.status === 'incoming'
                  ? 'Incoming Call'
                  : call.status === 'dialing'
                    ? 'Calling…'
                    : `In Call · ${call.step}`}
              </div>
              <div className="mt-1 font-mono text-xl font-bold text-white">
                {call.remoteNumber}
              </div>
              <div className="mt-3 max-h-36 overflow-y-auto rounded-2xl bg-slate-900/90 p-3 text-left text-xs leading-relaxed text-slate-100 ring-1 ring-white/10">
                {call.promptText}
              </div>
            </div>

            {call.status === 'incoming' ? (
              <div className="flex items-center justify-around pb-4">
                <button
                  type="button"
                  onClick={pressEnd}
                  aria-label="Decline call"
                  className="flex h-14 w-14 items-center justify-center rounded-full bg-red-600 text-white shadow-lg hover:bg-red-500"
                >
                  <PhoneOff className="h-6 w-6" />
                </button>
                <button
                  type="button"
                  onClick={pressCall}
                  aria-label="Answer call"
                  className="flex h-14 w-14 items-center justify-center rounded-full bg-emerald-500 text-white shadow-lg hover:bg-emerald-400"
                >
                  <Phone className="h-6 w-6" />
                </button>
              </div>
            ) : (
              <div className="flex flex-col gap-3">
                {call.status === 'active' && !call.ended && call.expect === 'speech' && (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      if (!speechDraft.trim()) return;
                      submitSpeechText(speechDraft);
                      setSpeechDraft('');
                    }}
                    className="flex items-center gap-1.5"
                  >
                    <input
                      type="text"
                      value={speechDraft}
                      onChange={(e) => setSpeechDraft(e.target.value)}
                      placeholder={recording ? 'Listening…' : 'Say or type…'}
                      className="min-w-0 flex-1 rounded-full border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
                    />
                    <button
                      type="button"
                      onClick={toggleRecord}
                      aria-label={recording ? 'Stop recording' : 'Record voice'}
                      className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${
                        recording ? 'animate-pulse bg-red-600 text-white' : 'bg-slate-800 text-amber-300'
                      }`}
                    >
                      {recording ? <Square className="h-3 w-3" /> : <Mic className="h-3.5 w-3.5" />}
                    </button>
                    <button
                      type="submit"
                      className="shrink-0 rounded-full bg-sky-500 px-2.5 py-1.5 text-xs font-semibold text-slate-950"
                    >
                      Send
                    </button>
                  </form>
                )}

                {call.status === 'active' && !call.ended && (showInCallKeypad || call.expect === 'dtmf') && (
                  <div>
                    {call.dtmfBuffer && (
                      <div className="mb-1 font-mono text-xs text-sky-300">
                        Digits: {call.dtmfBuffer}
                      </div>
                    )}
                    <div className="grid grid-cols-3 justify-items-center gap-1.5">
                      {SMART_KEYS.map((k) => (
                        <button
                          key={k.digit}
                          type="button"
                          onClick={() => pressDigit(k.digit)}
                          className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-800 text-sm font-semibold text-white hover:bg-slate-700"
                        >
                          {k.digit}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <div className="flex items-center justify-center gap-4">
                  {call.status === 'active' && !call.ended && (
                    <button
                      type="button"
                      onClick={() => setShowInCallKeypad((v) => !v)}
                      className="rounded-full bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
                    >
                      Keypad
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={pressEnd}
                    aria-label="End call"
                    className="flex h-14 w-14 items-center justify-center rounded-full bg-red-600 text-white shadow-lg transition hover:bg-red-500 active:scale-95"
                  >
                    <PhoneOff className="h-6 w-6" />
                  </button>
                </div>
              </div>
            )}
          </div>
        ) : smartApp === 'home' ? (
          <div className="flex flex-1 flex-col justify-between p-6">
            <div className="mt-4 text-center">
              <div className="text-4xl font-bold tracking-tight text-white tabular-nums drop-shadow">
                {clock}
              </div>
              <div className="mt-1 text-xs text-slate-400">SIM: {simPhone}</div>
              <div className="mt-3 inline-block rounded-full bg-black/55 px-3 py-1 text-[11px] font-medium text-white ring-1 ring-white/15">
                Kaam Line: {KAAMLINE_NUMBER}
              </div>
            </div>

            {/* Just the two app icons: Phone and Messages */}
            <div className="mb-8 grid grid-cols-2 gap-6 px-4">
              <button
                type="button"
                onClick={() => openSmartApp('phone')}
                className="group flex flex-col items-center gap-2 rounded-2xl p-2 transition hover:bg-white/5 active:scale-95"
              >
                <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-400 to-emerald-600 text-white shadow-lg shadow-emerald-950/60">
                  <Phone className="h-8 w-8" />
                </span>
                <span className="text-xs font-medium text-slate-200">Phone</span>
              </button>

              <button
                type="button"
                onClick={() => openSmartApp('messages')}
                className="group relative flex flex-col items-center gap-2 rounded-2xl p-2 transition hover:bg-white/5 active:scale-95"
              >
                <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-sky-400 to-blue-600 text-white shadow-lg shadow-blue-950/60">
                  <MessageSquare className="h-8 w-8" />
                </span>
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-3 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
                <span className="text-xs font-medium text-slate-200">Messages</span>
              </button>
            </div>
          </div>
        ) : smartApp === 'phone' ? (
          <div className="flex flex-1 flex-col justify-between px-5 pt-3 pb-4">
            <div className="flex items-center justify-between">
              <button
                type="button"
                onClick={() => openSmartApp('home')}
                aria-label="Back to home"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
              <span className="text-xs font-semibold text-slate-300">Dialer</span>
              <span className="w-7" />
            </div>

            {/* Typed number display */}
            <div className="my-2 flex min-h-[52px] items-center justify-between rounded-xl bg-slate-900/90 px-3 py-2 ring-1 ring-white/10">
              <span className="flex-1 truncate text-center font-mono text-2xl font-bold tracking-wider text-white">
                {dialed || <span className="text-sm font-normal text-slate-500">Enter number</span>}
              </span>
              {dialed && (
                <button
                  type="button"
                  onClick={backspaceDialed}
                  aria-label="Backspace"
                  className="ml-2 rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
                >
                  <Delete className="h-4 w-4" />
                </button>
              )}
            </div>

            {/* Large round dialer keys */}
            <div className="grid grid-cols-3 justify-items-center gap-2.5">
              {SMART_KEYS.map((k) => (
                <button
                  key={k.digit}
                  type="button"
                  onClick={() => pressDigit(k.digit)}
                  aria-label={`Dial ${k.digit}`}
                  className="flex h-14 w-14 flex-col items-center justify-center rounded-full bg-slate-800/90 text-white shadow-sm ring-1 ring-white/10 transition hover:bg-slate-700 active:scale-92"
                >
                  <span className="text-xl font-semibold leading-none">{k.digit}</span>
                  {k.sub && (
                    <span className="mt-0.5 text-[9px] tracking-widest text-slate-400">
                      {k.sub}
                    </span>
                  )}
                </button>
              ))}
            </div>

            {/* Green Call button */}
            <div className="mt-2 flex justify-center">
              <button
                type="button"
                onClick={pressCall}
                aria-label="Call"
                className="flex h-14 w-14 items-center justify-center rounded-full bg-emerald-500 text-white shadow-lg shadow-emerald-950/60 transition hover:bg-emerald-400 active:scale-95"
              >
                <Phone className="h-6 w-6" />
              </button>
            </div>
          </div>
        ) : (
          <div className="flex flex-1 flex-col overflow-hidden p-3">
            <div className="flex items-center justify-between border-b border-white/10 pb-2">
              <button
                type="button"
                onClick={() => openSmartApp('home')}
                aria-label="Back to home"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white"
              >
                <ArrowLeft className="h-4 w-4" />
              </button>
              <span className="text-sm font-semibold text-white">Messages</span>
              <span className="w-7" />
            </div>

            <div className="flex-1 space-y-2 overflow-y-auto py-3">
              {messagesLoading ? (
                <div className="py-8 text-center text-xs text-slate-400">Loading messages…</div>
              ) : messages.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center text-center text-slate-400">
                  <MessageSquare className="mb-2 h-8 w-8 text-sky-400/70" />
                  <p className="text-xs font-medium text-slate-300">No messages yet</p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    SMS for {simPhone} will appear here.
                  </p>
                </div>
              ) : (
                messages.map((m) => (
                  <div
                    key={m.id}
                    className={`flex flex-col ${m.direction === 'in' ? 'items-end' : 'items-start'}`}
                  >
                    <div
                      className={`max-w-[85%] rounded-2xl px-3 py-2 text-xs leading-snug ${
                        m.direction === 'in'
                          ? 'rounded-br-sm bg-sky-500 text-slate-950'
                          : 'rounded-bl-sm bg-slate-800 text-slate-100'
                      }`}
                    >
                      {m.direction === 'out' && (
                        <div className="mb-0.5 text-[10px] font-semibold text-sky-300">
                          {m.sender}
                        </div>
                      )}
                      <div>{m.body}</div>
                    </div>
                    <span className="mt-0.5 px-1 text-[9px] text-slate-500">
                      {m.created_at
                        ? new Date(m.created_at).toLocaleTimeString('en-IN', {
                            timeZone: 'Asia/Kolkata',
                            hour: '2-digit',
                            minute: '2-digit',
                            hour12: false,
                          })
                        : ''}
                    </span>
                  </div>
                ))
              )}
            </div>

            {/* Quick digit chips + text box */}
            <div className="border-t border-white/10 pt-2">
              <div className="mb-1.5 flex gap-1.5">
                {['1', '2', '9', '0'].map((d) => (
                  <button
                    key={d}
                    type="button"
                    onClick={() => sendSmsReply(d)}
                    className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] font-semibold text-sky-300 hover:bg-slate-700"
                  >
                    {d}
                  </button>
                ))}
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!draft.trim()) return;
                  sendSmsReply(draft);
                  setDraft('');
                }}
                className="flex items-center gap-1.5"
              >
                <input
                  type="text"
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder="Reply (1, 2, 9, 0)…"
                  className="flex-1 rounded-full border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white placeholder:text-slate-500"
                />
                <button
                  type="submit"
                  aria-label="Send SMS"
                  className="flex h-8 w-8 items-center justify-center rounded-full bg-sky-500 text-slate-950 hover:bg-sky-400"
                >
                  <Send className="h-3.5 w-3.5" />
                </button>
              </form>
            </div>
          </div>
        )}
      </div>

      {/* Home gesture bar */}
      <div className="flex justify-center bg-slate-950 py-2">
        <button
          type="button"
          onClick={() => openSmartApp('home')}
          aria-label="Home"
          className="h-1.5 w-24 rounded-full bg-slate-600 transition hover:bg-slate-400"
        />
      </div>
    </div>
  );
}
