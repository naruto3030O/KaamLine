import { useEffect, useRef, useState } from 'react';
import { Phone, PhoneOff, Mail, ChevronUp, ChevronDown, Signal } from 'lucide-react';
import wallpaper from '../assets/wallpaper/keypad.webp';
import { KAAMLINE_NUMBER, useCall, useMessages, usePhoneStore } from '../store/phoneStore';

interface KeyDef {
  digit: string;
  en: string;
  hi: string;
}

const KEYPAD_ROWS: KeyDef[][] = [
  [
    { digit: '1', en: 'oo', hi: 'अ-ऊ' },
    { digit: '2', en: 'abc', hi: 'क-ङ' },
    { digit: '3', en: 'def', hi: 'च-ञ' },
  ],
  [
    { digit: '4', en: 'ghi', hi: 'ट-ण' },
    { digit: '5', en: 'jkl', hi: 'त-न' },
    { digit: '6', en: 'mno', hi: 'प-म' },
  ],
  [
    { digit: '7', en: 'pqrs', hi: 'य-व' },
    { digit: '8', en: 'tuv', hi: 'श-ह' },
    { digit: '9', en: 'wxyz', hi: 'क्ष-ज्ञ' },
  ],
  [
    { digit: '*', en: '+', hi: '। ़' },
    { digit: '0', en: '␣', hi: '०' },
    { digit: '#', en: '⇧', hi: 'ं ः' },
  ],
];

export function KeypadPhone() {
  const {
    keypadScreen,
    menuIndex,
    inboxIndex,
    replyText,
    navigateKeypad,
    pressLeftSoft,
    pressRightSoft,
  } = usePhoneStore();
  const { call, dialed, pressDigit, pressCall, pressEnd } = useCall();
  const { messages, messagesLoading, unreadCount, simPhone } = useMessages();

  const [pressedKey, setPressedKey] = useState<string | null>(null);
  // In an open message, Up/Down scroll the text (a long scheme SMS), as on a real phone.
  const msgBodyRef = useRef<HTMLDivElement | null>(null);
  const nav = (dir: 'up' | 'down' | 'select') => {
    if (keypadScreen === 'message' && dir !== 'select' && msgBodyRef.current) {
      msgBodyRef.current.scrollBy({ top: dir === 'up' ? -56 : 56, behavior: 'smooth' });
      return;
    }
    navigateKeypad(dir);
  };
  const navRef = useRef(nav);
  navRef.current = nav;

  // The inbox fills the screen and scrolls like a real phone; the selected message stays in view.
  const inboxListRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    if (keypadScreen !== 'inbox') return;
    const list = inboxListRef.current;
    const el = list?.querySelector<HTMLElement>('[data-active]');
    if (!list || !el) return;
    // Scroll only the list (not the whole screen), just enough to show the selected message.
    if (el.offsetTop < list.scrollTop) list.scrollTop = el.offsetTop;
    else if (el.offsetTop + el.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = el.offsetTop + el.offsetHeight - list.clientHeight;
    }
  }, [keypadScreen, inboxIndex, messages.length]);
  const [clock, setClock] = useState(() => formatIstTime());
  const [dateStr, setDateStr] = useState(() => formatIstDate());

  useEffect(() => {
    const id = window.setInterval(() => {
      setClock(formatIstTime());
      setDateStr(formatIstDate());
    }, 15000);
    return () => clearInterval(id);
  }, []);

  // Physical keyboard support (digits, Enter, Esc, Backspace, Arrows)
  useEffect(() => {
    const flash = (k: string) => {
      setPressedKey(k);
      window.setTimeout(() => setPressedKey((cur) => (cur === k ? null : cur)), 110);
    };

    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === 'INPUT' || target.tagName === 'SELECT' || target.tagName === 'TEXTAREA')) {
        return;
      }

      if (/^[0-9*#]$/.test(e.key)) {
        e.preventDefault();
        flash(e.key);
        pressDigit(e.key);
      } else if (e.key === 'Enter') {
        e.preventDefault();
        flash('CALL');
        if (keypadScreen === 'home' || keypadScreen === 'menu') {
          navigateKeypad('select');
        } else {
          pressCall();
        }
      } else if (e.key === 'Backspace') {
        e.preventDefault();
        flash('RIGHT');
        pressRightSoft();
      } else if (e.key === 'Escape') {
        e.preventDefault();
        flash('END');
        pressEnd();
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        flash('UP');
        navRef.current('up');
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        flash('DOWN');
        navRef.current('down');
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [keypadScreen, navigateKeypad, pressCall, pressDigit, pressEnd, pressRightSoft]);

  const leftLabel =
    keypadScreen === 'home'
      ? 'Menu'
      : keypadScreen === 'menu'
        ? 'Open'
        : keypadScreen === 'dialer'
          ? 'Call'
          : keypadScreen === 'incoming'
            ? 'Answer'
            : keypadScreen === 'in_call' && call.dtmfBuffer
              ? 'Send'
              : keypadScreen === 'inbox'
                ? messages.length > 0
                  ? 'Open'
                  : ''
                : keypadScreen === 'message'
                  ? 'Reply'
                  : keypadScreen === 'reply'
                    ? 'Send'
                    : '';

  const rightLabel =
    keypadScreen === 'home'
      ? 'Dial'
      : keypadScreen === 'dialer'
        ? dialed.length > 0
          ? 'Clear'
          : 'Back'
        : keypadScreen === 'inbox' || keypadScreen === 'message'
          ? 'Back'
          : keypadScreen === 'reply'
            ? replyText.length > 0
              ? 'Clear'
              : 'Back'
            : keypadScreen === 'in_call'
              ? 'Clear'
              : keypadScreen === 'calling' || keypadScreen === 'incoming'
                ? 'End'
                : 'Home';

  return (
    <div
      className="relative mx-auto flex w-[290px] flex-col items-center rounded-[38px] border-2 border-slate-700/80 bg-gradient-to-b from-[#17233b] via-[#101a2e] to-[#0b1220] px-5 pt-5 pb-6 shadow-[0_24px_60px_rgba(0,0,0,0.65),inset_0_1px_1px_rgba(255,255,255,0.14)]"
      aria-label="KaamPhone keypad handset"
    >
      {/* Earpiece slot */}
      <div className="mb-3 flex items-center gap-1.5">
        <span className="h-1.5 w-14 rounded-full bg-slate-950 shadow-[inset_0_1px_2px_rgba(0,0,0,0.9),0_1px_0_rgba(255,255,255,0.08)]" />
      </div>

      {/* Non-touchable 4:5 colour screen */}
      <div
        className="pointer-events-none relative isolate flex aspect-[4/5] w-full flex-col justify-between overflow-hidden rounded-xl border-[3px] border-slate-950 bg-slate-950 p-2.5 text-slate-100 shadow-[inset_0_2px_8px_rgba(0,0,0,0.8)] select-none"
        aria-live="polite"
      >
        <Wallpaper src={wallpaper} sharp={keypadScreen === 'home'} position="bottom" />
        {/* Top status bar */}
        <div className="flex items-center justify-between border-b border-white/10 pb-1 text-[10px] text-sky-200/90">
          <div className="flex items-center gap-1">
            <Signal className="h-3 w-3 text-emerald-400" />
            <span className="font-medium tracking-tight">KaamNet</span>
          </div>
          <span className="font-mono text-[9px] text-slate-300">{simPhone.slice(-4)}</span>
          <div className="flex items-center gap-1">
            {unreadCount > 0 && <Mail className="h-3 w-3 text-amber-300" />}
            <div className="flex h-2.5 w-4 items-center rounded-[2px] border border-emerald-400/80 p-[1px]">
              <div className="h-full w-3/4 bg-emerald-400" />
            </div>
          </div>
        </div>

        {/* Screen body */}
        <div className={`flex min-h-0 flex-1 flex-col py-2 ${keypadScreen === 'home' ? 'justify-between' : 'justify-center'}`}>
          {keypadScreen === 'home' && (
            <div className="flex flex-1 flex-col items-center justify-between text-center">
              <div>
                <div className="text-2xl font-bold tracking-tight text-white tabular-nums drop-shadow">{clock}</div>
                <div className="text-[10px] text-white/80">{dateStr}</div>
              </div>
              <div className="rounded-md bg-black/55 px-2.5 py-1 text-[11px] font-medium text-white ring-1 ring-white/15">
                Kaam Line: {KAAMLINE_NUMBER}
              </div>
              {unreadCount > 0 && (
                <div className="mt-2 flex items-center gap-1 text-[11px] text-amber-300">
                  <Mail className="h-3.5 w-3.5" />
                  <span>{unreadCount} new SMS</span>
                </div>
              )}
            </div>
          )}

          {keypadScreen === 'menu' && (
            <div className="flex flex-col gap-1.5">
              <div className="mb-1 text-center text-[11px] font-semibold tracking-wider text-sky-300 uppercase">
                Menu
              </div>
              {[
                { label: 'Phone', icon: Phone },
                { label: 'Messages', icon: Mail },
              ].map((item, idx) => {
                const Icon = item.icon;
                const active = menuIndex === idx;
                return (
                  <div
                    key={item.label}
                    className={`flex items-center gap-2 rounded-md px-2.5 py-2 text-xs font-medium ${
                      active
                        ? 'bg-sky-500 text-slate-950 shadow-sm'
                        : 'bg-slate-800/70 text-slate-200'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{item.label}</span>
                  </div>
                );
              })}
            </div>
          )}

          {keypadScreen === 'dialer' && (
            <div className="flex flex-col justify-between gap-2">
              <div className="text-[10px] font-medium tracking-wider text-sky-300 uppercase">
                Enter number
              </div>
              <div className="min-h-[56px] break-all rounded-lg bg-slate-950/80 px-2.5 py-2 font-mono text-xl font-semibold tracking-wider text-white ring-1 ring-white/10">
                {dialed || <span className="text-slate-600">_</span>}
              </div>
              {/* Stays while typing, so the tester always knows which number to dial */}
              <div className="text-[11px] leading-snug text-slate-300">
                Type and call at <span className="font-semibold text-sky-300">1800-1800</span>
                <span className="block text-[10px] text-slate-500">then press the green key</span>
              </div>
            </div>
          )}

          {keypadScreen === 'calling' && (
            <div className="flex flex-col items-center text-center">
              <div className="mb-2 flex h-10 w-10 animate-pulse items-center justify-center rounded-full bg-emerald-500/20 text-emerald-400 ring-2 ring-emerald-400/50">
                <Phone className="h-5 w-5" />
              </div>
              <div className="text-xs font-semibold text-emerald-300">Calling…</div>
              <div className="mt-1 font-mono text-base font-bold text-white">
                {call.remoteNumber}
              </div>
              <div className="mt-2 px-1 text-[10px] leading-snug text-slate-300">
                {call.promptText}
              </div>
            </div>
          )}

          {keypadScreen === 'incoming' && (
            <div className="flex flex-col items-center text-center">
              <div className="mb-2 flex h-11 w-11 animate-bounce items-center justify-center rounded-full bg-sky-500/25 text-sky-300 ring-2 ring-sky-400">
                <Phone className="h-5 w-5" />
              </div>
              <div className="text-[10px] font-semibold tracking-wider text-sky-300 uppercase">
                Incoming Call
              </div>
              <div className="mt-1 text-sm font-bold text-white">{call.remoteNumber === KAAMLINE_NUMBER ? 'Kaam Line' : 'Unknown number'}</div>
              <div className="font-mono text-xs text-slate-300">{call.remoteNumber}</div>
              <div className="mt-2 text-[10px] text-emerald-300">
                Press Green key to answer
              </div>
            </div>
          )}

          {keypadScreen === 'in_call' && (
            <div className="flex min-h-0 flex-1 flex-col justify-between gap-1.5 overflow-hidden">
              <div className="flex items-center justify-between text-[10px] text-emerald-300">
                <span className="font-semibold">{call.remoteNumber === KAAMLINE_NUMBER ? 'Kaam Line' : call.remoteNumber}</span>
                <span className="font-mono text-[9px] text-slate-400">{call.step}</span>
              </div>
              <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden rounded-md bg-slate-950/75 p-2 text-[11px] leading-snug text-slate-100 [overflow-wrap:anywhere] [scrollbar-color:#38bdf8_transparent] [scrollbar-width:thin]">
                {call.promptText}
              </div>
              {call.ended ? (
                <div className="text-center text-[10px] font-medium text-emerald-300">
                  Call finished · Press Red key
                </div>
              ) : call.expect === 'dtmf' ? (
                <div className="rounded bg-slate-950 px-2 py-1 font-mono text-xs text-sky-300 ring-1 ring-white/10">
                  {call.dtmfBuffer ? `Input: ${call.dtmfBuffer}` : 'Press keypad digits…'}
                </div>
              ) : call.expect === 'speech' ? (
                <div className="rounded bg-amber-500/15 px-2 py-1 text-center text-[10px] text-amber-200 ring-1 ring-amber-400/30">
                  {call.step === 'menu_wage_issue'
                    ? 'Speak / type below OR press 1, 2, 3, 0'
                    : 'Speak / type below ↓'}
                </div>
              ) : null}
            </div>
          )}

          {keypadScreen === 'inbox' && (
            <div className="flex min-h-0 flex-1 flex-col">
              <div className="mb-1 flex items-center justify-between text-[10px] font-semibold tracking-wider text-sky-300 uppercase">
                <span>Messages</span>
                <span>{messages.length}</span>
              </div>
              {messagesLoading ? (
                <div className="flex flex-1 items-center justify-center text-[11px] text-slate-400">
                  Loading…
                </div>
              ) : messages.length === 0 ? (
                <div className="flex flex-1 flex-col items-center justify-center text-center text-[11px] text-slate-400">
                  <Mail className="mb-1 h-5 w-5 text-slate-500" />
                  <span>No SMS yet</span>
                </div>
              ) : (
                <div ref={inboxListRef}
                  className="relative flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto pr-1 [scrollbar-color:#38bdf8_transparent] [scrollbar-width:thin]">
                  {messages.map((m, actualIdx) => ({ m, actualIdx })).reverse().map(({ m, actualIdx }) => {
                    const active = actualIdx === Math.min(inboxIndex, messages.length - 1);
                    return (
                      <div
                        key={m.id}
                        data-active={active || undefined}
                        className={`rounded-md px-2 py-1 text-[11px] leading-tight ${
                          active ? 'bg-sky-500 text-slate-950' : 'bg-slate-800/70 text-slate-200'
                        }`}
                      >
                        <div className="flex items-center justify-between font-semibold">
                          <span className="truncate">
                            {m.direction === 'out' ? m.sender : 'You'}
                          </span>
                          <span className={`text-[9px] ${active ? 'text-slate-900' : 'text-slate-400'}`}>
                            {formatMsgIst(m.created_at)}
                          </span>
                        </div>
                        <div className={`truncate text-[10px] ${active ? 'text-slate-900' : 'text-slate-300'}`}>
                          {m.body}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {keypadScreen === 'message' && messages[inboxIndex] && (
            <div className="flex min-h-0 flex-1 flex-col justify-between gap-1 overflow-hidden">
              <div className="flex items-center justify-between text-[10px] text-sky-300">
                <span className="font-semibold">
                  {messages[inboxIndex].direction === 'out'
                    ? messages[inboxIndex].sender
                    : 'Sent by you'}
                </span>
                <span>{formatMsgIst(messages[inboxIndex].created_at)}</span>
              </div>
              <div ref={msgBodyRef} className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden rounded-md bg-slate-950/70 p-2 text-[11px] leading-snug text-slate-100 [overflow-wrap:anywhere] [scrollbar-color:#38bdf8_transparent] [scrollbar-width:thin]">
                {messages[inboxIndex].body}
              </div>
            </div>
          )}

          {keypadScreen === 'reply' && (
            <div className="flex flex-col justify-between gap-2">
              <div className="text-[10px] font-medium tracking-wider text-sky-300 uppercase">
                Reply with digits
              </div>
              <div className="min-h-[52px] rounded-lg bg-slate-950/80 px-2.5 py-2 font-mono text-xl font-semibold tracking-wider text-white ring-1 ring-white/10">
                {replyText || <span className="text-slate-600">_</span>}
              </div>
              <div className="text-[10px] text-slate-400">
                1=Yes/Apply · 2=No · 9=Pause · 0=Fraud
              </div>
            </div>
          )}
        </div>

        {/* Soft-key bar */}
        <div className="flex items-center justify-between border-t border-white/10 pt-1 text-[11px] font-semibold text-sky-300">
          <span>{leftLabel}</span>
          <span>{rightLabel}</span>
        </div>
      </div>

      {/* Brand text */}
      <div className="mt-2.5 mb-2 text-xs font-bold tracking-[0.22em] text-slate-300/90 uppercase">
        KaamPhone
      </div>

      {/* Soft keys + Green Call + Center Nav + Red End */}
      <div className="mb-3 grid w-full grid-cols-3 items-center gap-2">
        <div className="flex flex-col gap-2">
          <button
            type="button"
            onClick={pressLeftSoft}
            aria-label="Left soft key"
            className={`key-3d h-7 rounded-md text-[10px] font-semibold text-slate-200 ${
              pressedKey === 'LEFT' ? 'is-pressed' : ''
            }`}
          >
            ──
          </button>
          <button
            type="button"
            onClick={pressCall}
            aria-label="Call / Answer"
            className={`key-3d-green flex h-9 items-center justify-center rounded-lg text-white ${
              pressedKey === 'CALL' ? 'is-pressed' : ''
            }`}
          >
            <Phone className="h-4 w-4" />
          </button>
        </div>

        {/* Center round nav pad */}
        <div className="flex items-center justify-center">
          <div className="key-3d-nav relative flex h-[68px] w-[68px] flex-col items-center justify-between rounded-full p-1">
            <button
              type="button"
              onClick={() => nav('up')}
              aria-label="Navigate up"
              className={`flex h-5 w-8 items-center justify-center rounded-t-full text-slate-300 hover:text-white ${
                pressedKey === 'UP' ? 'text-sky-300' : ''
              }`}
            >
              <ChevronUp className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => navigateKeypad('select')}
              aria-label="Select"
              className="h-6 w-6 rounded-full bg-slate-900/80 ring-1 ring-slate-500/60 hover:bg-slate-800"
            />
            <button
              type="button"
              onClick={() => nav('down')}
              aria-label="Navigate down"
              className={`flex h-5 w-8 items-center justify-center rounded-b-full text-slate-300 hover:text-white ${
                pressedKey === 'DOWN' ? 'text-sky-300' : ''
              }`}
            >
              <ChevronDown className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <div className="flex flex-col gap-2">
          <button
            type="button"
            onClick={pressRightSoft}
            aria-label="Right soft key"
            className={`key-3d h-7 rounded-md text-[10px] font-semibold text-slate-200 ${
              pressedKey === 'RIGHT' ? 'is-pressed' : ''
            }`}
          >
            ──
          </button>
          <button
            type="button"
            onClick={pressEnd}
            aria-label="End / Home"
            className={`key-3d-red flex h-9 items-center justify-center rounded-lg text-white ${
              pressedKey === 'END' ? 'is-pressed' : ''
            }`}
          >
            <PhoneOff className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* 3x4 3D Keypad */}
      <div className="grid w-full grid-cols-3 gap-2">
        {KEYPAD_ROWS.flat().map((k) => (
          <button
            key={k.digit}
            type="button"
            onClick={() => pressDigit(k.digit)}
            aria-label={`Key ${k.digit}`}
            className={`key-3d flex h-11 items-center justify-between rounded-xl px-2.5 text-left ${
              pressedKey === k.digit ? 'is-pressed' : ''
            }`}
          >
            <span className="text-base font-bold text-white">{k.digit}</span>
            <span className="flex flex-col items-end leading-none">
              <span className="text-[9px] font-medium tracking-wider text-slate-300 uppercase">
                {k.en}
              </span>
              <span className="mt-0.5 text-[9px] text-sky-300/85">{k.hi}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

function formatIstTime(): string {
  return new Date().toLocaleTimeString('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

function formatIstDate(): string {
  return new Date().toLocaleDateString('en-IN', {
    timeZone: 'Asia/Kolkata',
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  });
}

function formatMsgIst(iso: string | null): string {
  if (!iso) return '';
  return new Date(iso).toLocaleTimeString('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

/** The home screen shows the wallpaper sharp; every other screen shows it blurred and dimmed behind the text. */
export function Wallpaper({ src, sharp, position = 'center' }: { src: string; sharp: boolean; position?: 'center' | 'bottom' }) {
  return (
    <div aria-hidden
      className={`absolute inset-0 -z-10 bg-cover transition-[filter,transform] duration-300 motion-reduce:transition-none ${position === 'bottom' ? 'bg-bottom' : 'bg-center'} ${sharp ? '' : 'scale-110 blur-md brightness-[.35]'}`}
      style={{ backgroundImage: `url(${src})` }} />
  );
}
