import { create } from 'zustand';
import { useShallow } from 'zustand/react/shallow';
import {
  answerCall,
  createCall,
  fetchMessages,
  fetchPhoneState,
  hangupCall,
  runFollowupsDemo,
  runRemindersDemo,
  sendCallInput,
  sendInboundSms,
  translateToEnglish,
  triggerScamDemo,
  sendSchemeDemo,
  type ApiPhoneMessage,
  type IvrStep,
} from '../api/phoneApi';
import { playBeep, playClick, playDtmf, startRing, stopRing } from '../audio/sound';
import { playPromptAudio, stopPromptAudio } from '../audio/voice';

export type PhoneMode = 'keypad' | 'smartphone';

export type KeypadScreen =
  | 'home'
  | 'menu'
  | 'dialer'
  | 'calling'
  | 'incoming'
  | 'in_call'
  | 'inbox'
  | 'message'
  | 'reply';

export type SmartApp = 'home' | 'phone' | 'messages';

export interface SimProfile {
  phone: string;
  label: string;
  note: string;
  youth?: boolean;
}

export const DEMO_SIMS: SimProfile[] = [
  // Young first-job seekers first (seeded by backend/seed_demo.py): rural youth are who Kaam Line is for.
  { phone: '+919100000007', label: 'Pooja Kumari', note: '999002 · shop/tailoring · first job', youth: true },
  { phone: '+919100000008', label: 'Rahul Verma', note: '999001 · shop/delivery · first job', youth: true },
  { phone: '+919100000009', label: 'Sneha Patel', note: '999003 · tailoring · first job (en-IN)', youth: true },
  { phone: '+919100000001', label: 'Asha Kumari', note: '999001 · construction/farm' },
  { phone: '+919100000002', label: 'Bablu Yadav', note: '999001 · construction' },
  { phone: '+919100000003', label: 'Chandni Devi', note: '999002 · farm/domestic' },
  { phone: '+919100000004', label: 'Deepak Verma', note: '999002 · electrical/const' },
  { phone: '+919100000005', label: 'Farhan Ali', note: '999003 · factory/tailoring (en-IN)' },
  { phone: '+919100000006', label: 'Geeta Rani', note: '999004 · farm' },
];

export const KAAMLINE_NUMBER = '18001800';

/** A number that has never called Kaam Line: every tester starts as a brand-new worker. */
function freshPhone(): string {
  return `+9199${Math.floor(10000000 + Math.random() * 89999999)}`;
}

export type PhoneMessage = ApiPhoneMessage;

export interface CallState {
  callId: number | null;
  status: 'idle' | 'dialing' | 'incoming' | 'active';
  remoteNumber: string;
  step: string;
  language: string;
  promptText: string;
  expect: 'dtmf' | 'speech' | 'none';
  maxDigits: number;
  dtmfBuffer: string;
  ended: boolean;
  submitting: boolean;
}

export interface TranscriptEntry {
  id: string;
  who: 'system' | 'agent' | 'worker' | 'caller';   // caller: someone else, e.g. the fake caller in the scam scene
  text: string;
  englishText?: string;
  time: string;
}

interface PhoneStore {
  mode: PhoneMode;
  callMode: 'ai' | 'ivr';
  simPhone: string;
  soundEnabled: boolean;
  dialed: string;
  registered: boolean;
  backendOnline: boolean;

  keypadScreen: KeypadScreen;
  menuIndex: number;
  inboxIndex: number;
  replyText: string;

  smartApp: SmartApp;

  messages: PhoneMessage[];
  messagesLoading: boolean;
  unreadCount: number;
  call: CallState;
  transcript: TranscriptEntry[];

  setMode: (mode: PhoneMode) => void;
  setCallMode: (callMode: 'ai' | 'ivr') => void;
  setSimPhone: (phone: string) => void;
  createNewSim: () => void;
  setSoundEnabled: (enabled: boolean) => void;
  pressDigit: (digit: string) => void;
  backspaceDialed: () => void;
  clearDialed: () => void;
  navigateKeypad: (dir: 'up' | 'down' | 'select') => void;
  pressLeftSoft: () => void;
  pressRightSoft: () => void;
  pressCall: () => Promise<void>;
  pressEnd: () => Promise<void>;
  openSmartApp: (app: SmartApp) => void;
  addTranscript: (who: TranscriptEntry['who'], text: string) => void;
  clearTranscript: () => void;
  setReplyText: (text: string) => void;
  pollState: () => Promise<void>;
  loadMessages: () => Promise<void>;
  sendSmsReply: (body: string) => Promise<void>;
  submitSpeechText: (text: string) => Promise<void>;
  submitSpeechAudio: (audio: Blob, fallbackText?: string) => Promise<void>;
  submitDtmfBuffer: () => Promise<void>;
  triggerFollowupsDemo: () => Promise<void>;
  reminderDelaySec: number;
  setReminderDelaySec: (sec: number) => void;
  triggerRemindersDemo: (immediate?: boolean) => Promise<void>;
  triggerScam: (type: 'sms' | 'call') => Promise<void>;
  sendScheme: () => Promise<void>;
}

const IDLE_CALL: CallState = {
  callId: null,
  status: 'idle',
  remoteNumber: '',
  step: 'idle',
  language: 'hi-IN',
  promptText: '',
  expect: 'none',
  maxDigits: 0,
  dtmfBuffer: '',
  ended: false,
  submitting: false,
};

function nowTime(): string {
  return new Date().toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}

function queueEnglishTranslation(
  entryId: string,
  rawText: string,
  lang: string,
  set: (fn: (s: PhoneStore) => Partial<PhoneStore>) => void,
  prefix = ''
) {
  const clean = rawText.trim();
  if (!clean) return;
  if (lang.startsWith('en') || /^[\x00-\x7F]+$/.test(clean)) {
    set((s) => ({
      transcript: s.transcript.map((e) => (e.id === entryId ? { ...e, englishText: prefix + clean } : e)),
    }));
    return;
  }
  translateToEnglish(clean, lang)
    .then((res) => {
      if (!res?.english) return;
      set((s) => ({
        transcript: s.transcript.map((e) => (e.id === entryId ? { ...e, englishText: prefix + res.english } : e)),
      }));
    })
    .catch(() => {});
}

/** The language an SMS is written in, from its script (SMS carry no language tag). */
function smsLang(text: string): string {
  if (/[\u0A00-\u0A7F]/.test(text)) return 'pa-IN';
  if (/[\u0C80-\u0CFF]/.test(text)) return 'kn-IN';
  if (/[\u0900-\u097F]/.test(text)) return 'hi-IN';
  return 'en-IN';
}

// SMS shown in the transcript (with an English version), so each one appears once. Only SMS that arrive
// while this page is open are added, so an old inbox does not flood the transcript.
const transcribedSms = new Set<number>();
const pageOpenedAt = Date.now();

function smsEntry(
  set: (fn: (s: PhoneStore) => Partial<PhoneStore>) => void,
  who: TranscriptEntry['who'],
  label: string,
  body: string,
  key: string
) {
  const id = `${Date.now()}-sms-${key}`;
  set((s) => ({ transcript: [...s.transcript, { id, who, text: `${label}"${body}"`, time: nowTime() }] }));
  queueEnglishTranslation(id, body, smsLang(body), set, label);
}

// No answer after the question: the call asks again, then warns, then ends (as a real phone line would).
const SILENCE_MS = { dtmf: 10000, speech: 12000 } as const;
let lastReminderCheck = 0;
let silenceTimer: number | null = null;

export function clearSilenceTimer(): void {
  if (silenceTimer !== null) {
    clearTimeout(silenceTimer);
    silenceTimer = null;
  }
}

function armSilenceTimer(
  set: (fn: (s: PhoneStore) => Partial<PhoneStore>) => void,
  get: () => PhoneStore
) {
  clearSilenceTimer();
  const { call } = get();
  if (call.callId === null || call.ended || call.status !== 'active' || call.expect === 'none') return;
  const { callId, step } = call;
  silenceTimer = window.setTimeout(async () => {
    silenceTimer = null;
    const now = get().call;
    if (now.callId !== callId || now.step !== step || now.ended || now.submitting || now.dtmfBuffer) return;
    set((s) => ({ call: { ...s.call, submitting: true } }));
    get().addTranscript('system', 'No answer.');
    try {
      applyStep(await sendCallInput(callId, { silence: true }), set, get);
    } catch {
      set((s) => ({ backendOnline: false, call: { ...s.call, submitting: false } }));
    }
  }, SILENCE_MS[call.expect]);
}

/** Unclear voice: the call stays quiet on the same question; a beep says it is listening again. */
function listenAgain(
  set: (fn: (s: PhoneStore) => Partial<PhoneStore>) => void,
  get: () => PhoneStore
) {
  set((s) => ({ call: { ...s.call, submitting: false } }));
  get().addTranscript('system', "Didn't catch that clearly. Speak again.");
  playBeep(get().soundEnabled);
  armSilenceTimer(set, get);
}

function applyStep(
  step: IvrStep,
  set: (fn: (s: PhoneStore) => Partial<PhoneStore>) => void,
  get: () => PhoneStore
) {
  const { soundEnabled, call } = get();
  const lang = step.language || call.language || 'hi-IN';
  clearSilenceTimer();
  playPromptAudio(step.audio_url, step.prompt_text, lang, soundEnabled).then(() => {
    if (step.expect === 'speech' && !step.ended) {
      playBeep(soundEnabled);
    }
    if (!step.ended && get().call.step === step.step) armSilenceTimer(set, get);
    // The line hangs up by itself after the last message, as a real call does.
    if (step.ended) {
      window.setTimeout(() => {
        const now = get().call;
        if (now.callId !== step.call_id || !now.ended) return;
        set((s) => ({
          keypadScreen: 'home',
          smartApp: 'home',
          call: { ...IDLE_CALL },
          transcript: [...s.transcript, { id: `${Date.now()}-end`, who: 'system', text: 'Call ended.', time: nowTime() }],
        }));
      }, 1200);
    }
  });
  const nowId = Date.now();
  const workerId = `${nowId}-w`;
  const agentId = `${nowId}-a`;
  const workerRaw = step.transcript
    ? step.step === 'safety_word_confirm'
      ? '[safety word spoken]'
      : step.transcript
    : '';
  const safePrompt =
    step.step === 'safety_word_confirm'
      ? '[Secret safety word confirmation prompt]'
      : step.step === 'followup_wage'
        ? '[Safety word spoken] Did you get the promised daily wage?'
        : step.prompt_text;

  set((s) => {
    const entries = [...s.transcript];
    if (workerRaw) {
      entries.push({
        id: workerId,
        who: 'worker',
        text: workerRaw,
        time: nowTime(),
      });
    }
    const fakeCaller = step.step.startsWith('scam');
    entries.push({
      id: agentId,
      who: fakeCaller ? 'caller' : 'agent',
      text: fakeCaller ? safePrompt : `[${step.step}] ${safePrompt}`,
      time: nowTime(),
    });
    return {
      keypadScreen: 'in_call',
      call: {
        ...s.call,
        callId: step.call_id,
        status: 'active',
        step: step.step,
        language: lang,
        promptText: step.prompt_text,
        expect: step.expect,
        maxDigits: step.max_digits,
        dtmfBuffer: '',
        ended: step.ended,
        submitting: false,
      },
      transcript: entries,
      backendOnline: true,
    };
  });

  if (workerRaw) queueEnglishTranslation(workerId, workerRaw, lang, set);
  queueEnglishTranslation(agentId, safePrompt, lang, set);

  if (step.ended) {
    get().pollState();
  }
}

export const usePhoneStore = create<PhoneStore>((set, get) => ({
  mode: 'keypad',
  callMode: 'ivr', // Classic IVR only: the step-by-step menu tested best (AI Voice option removed from the UI)
  simPhone: freshPhone(), // each visit starts with a new, unregistered number; demo workers are in the picker
  soundEnabled: true,
  dialed: '',
  registered: false,
  backendOnline: true,

  keypadScreen: 'home',
  menuIndex: 0,
  inboxIndex: 0,
  replyText: '',

  smartApp: 'home',

  messages: [],
  messagesLoading: false,
  unreadCount: 0,
  call: { ...IDLE_CALL },
  transcript: [
    {
      id: 'init',
      who: 'system',
      text: `Ready. Dial ${KAAMLINE_NUMBER} to test missed-call registration.`,
      time: nowTime(),
    },
  ],

  setMode: (mode) => set({ mode }),
  setCallMode: (callMode) => set({ callMode }),
  reminderDelaySec: 3600, // as in the real service: one hour without a reply
  setReminderDelaySec: (reminderDelaySec) => set({ reminderDelaySec }),

  setSimPhone: (simPhone) => {
    stopRing();
    set((s) => ({
      simPhone,
      messages: [],
      inboxIndex: 0,
      unreadCount: 0,
      call: { ...IDLE_CALL },
      keypadScreen: 'home',
      transcript: [
        ...s.transcript,
        { id: `${Date.now()}-sim`, who: 'system', text: `Switched SIM to ${simPhone}`, time: nowTime() },
      ],
    }));
    get().pollState();
    if (get().smartApp === 'messages') {
      get().loadMessages();
    }
  },

  createNewSim: () => {
    get().setSimPhone(freshPhone());
  },

  setSoundEnabled: (soundEnabled) => {
    if (!soundEnabled) stopRing();
    set({ soundEnabled });
  },

  setReplyText: (replyText) => set({ replyText }),

  pressDigit: (digit) => {
    const { soundEnabled, mode, keypadScreen, dialed, replyText, call } = get();
    if (call.status === 'active' && call.submitting) return;
    playDtmf(digit, soundEnabled);

    if (call.status === 'active' && !call.ended) clearSilenceTimer();

    // Star while the call waits for speech: hear the question again; hybrid speech+digit steps also accept digits
    if (call.status === 'active' && call.expect === 'speech' && !call.ended) {
      const hybridAllowed =
        digit === '*' ||
        (call.step === 'menu_wage_issue' && ['0', '1', '2', '3'].includes(digit)) ||
        (call.step === 'work' && digit === '9');
      if (hybridAllowed && call.callId !== null) {
        stopPromptAudio();
        set((s) => ({
          call: { ...s.call, submitting: true },
          transcript: digit === '*'
            ? s.transcript
            : [...s.transcript, { id: `${Date.now()}-dtmf`, who: 'worker', text: `Pressed ${digit}`, time: nowTime() }],
        }));
        sendCallInput(call.callId, { digit })
          .then((step) => applyStep(step, set, get))
          .catch(() => set((s) => ({ backendOnline: false, call: { ...s.call, submitting: false } })));
        return;
      }
    }

    // During active DTMF call step (barge-in: stop AI speech immediately)
    if (call.status === 'active' && call.expect === 'dtmf' && !call.ended) {
      stopPromptAudio();
      if (digit === '*' && call.dtmfBuffer === '') {
        set((s) => ({ call: { ...s.call, dtmfBuffer: '*' } }));
        get().submitDtmfBuffer();
        return;
      }
      if (digit === '*' && (call.step === 'pincode' || call.step === 'menu_edit_pincode')) {
        if (call.dtmfBuffer.length > 0) {
          set((s) => ({ call: { ...s.call, dtmfBuffer: s.call.dtmfBuffer.slice(0, -1) } }));
        }
        return;
      }
      if (digit === '#') {
        if (call.dtmfBuffer.length > 0) {
          get().submitDtmfBuffer();
        }
        return;
      }
      const nextBuf = call.dtmfBuffer + digit;
      set((s) => ({ call: { ...s.call, dtmfBuffer: nextBuf } }));
      const shouldAutoSubmit =
        call.maxDigits === 1 ||
        (call.step === 'work' && nextBuf === '*') ||
        (call.step.startsWith('menu_') && nextBuf === '0') ||
        ((call.step === 'pincode' || call.step === 'menu_edit_pincode') && nextBuf.length >= 6) ||
        ((call.step === 'menu_check_code' || call.step === 'menu_check_complaint') && nextBuf.length >= 4) ||
        (call.step === 'menu_report_scam' && nextBuf.length >= 10);
      if (shouldAutoSubmit) {
        get().submitDtmfBuffer();
      }
      return;
    }

    if (mode === 'keypad' && keypadScreen === 'reply') {
      if (replyText.length < 16) set({ replyText: replyText + digit });
      return;
    }

    if (mode === 'keypad') {
      if (keypadScreen === 'home' || keypadScreen === 'menu' || keypadScreen === 'dialer') {
        if (dialed.length < 15) set({ keypadScreen: 'dialer', dialed: dialed + digit });
        return;
      }
    }

    if (dialed.length < 15) set({ dialed: dialed + digit });
  },

  backspaceDialed: () => {
    const { soundEnabled, dialed, keypadScreen } = get();
    playClick(soundEnabled);
    if (dialed.length > 0) {
      set({ dialed: dialed.slice(0, -1) });
    } else if (keypadScreen === 'dialer') {
      set({ keypadScreen: 'home' });
    }
  },

  clearDialed: () => {
    playClick(get().soundEnabled);
    set({ dialed: '' });
  },

  navigateKeypad: (dir) => {
    const { soundEnabled, keypadScreen, menuIndex, inboxIndex, messages } = get();
    playClick(soundEnabled);

    if (keypadScreen === 'home') {
      set({ keypadScreen: 'menu', menuIndex: 0 });
      return;
    }

    if (keypadScreen === 'menu') {
      if (dir === 'up' || dir === 'down') {
        set({ menuIndex: menuIndex === 0 ? 1 : 0 });
      } else if (dir === 'select') {
        if (menuIndex === 0) set({ keypadScreen: 'dialer' });
        else {
          set({ keypadScreen: 'inbox', inboxIndex: Number.MAX_SAFE_INTEGER }); // newest first, like a real phone
          get().loadMessages();
        }
      }
      return;
    }

    if (keypadScreen === 'inbox' && messages.length > 0) {
      // The keypad inbox lists the newest message at the top, so Up moves to a newer one and Down to an older one.
      const cur = Math.min(inboxIndex, messages.length - 1);
      if (dir === 'up') set({ inboxIndex: Math.min(messages.length - 1, cur + 1) });
      else if (dir === 'down') set({ inboxIndex: Math.max(0, cur - 1) });
      else if (dir === 'select') set({ keypadScreen: 'message' });
    }
  },

  pressLeftSoft: () => {
    const { soundEnabled, keypadScreen, menuIndex, messages, replyText, call } = get();
    playClick(soundEnabled);

    if (keypadScreen === 'incoming' || call.status === 'incoming') {
      get().pressCall();
      return;
    }
    if (keypadScreen === 'home') {
      set({ keypadScreen: 'menu', menuIndex: 0 });
    } else if (keypadScreen === 'menu') {
      if (menuIndex === 0) set({ keypadScreen: 'dialer' });
      else {
        set({ keypadScreen: 'inbox', inboxIndex: Number.MAX_SAFE_INTEGER }); // newest first, like a real phone
        get().loadMessages();
      }
    } else if (keypadScreen === 'dialer') {
      get().pressCall();
    } else if (keypadScreen === 'inbox' && messages.length > 0) {
      set({ keypadScreen: 'message' });
    } else if (keypadScreen === 'message') {
      set({ keypadScreen: 'reply', replyText: '' });
    } else if (keypadScreen === 'reply') {
      const trimmed = replyText.trim();
      if (trimmed) {
        get().sendSmsReply(trimmed);
        set({ keypadScreen: 'inbox', replyText: '' });
      }
    }
  },

  pressRightSoft: () => {
    const { soundEnabled, keypadScreen, dialed, replyText, call } = get();
    playClick(soundEnabled);

    if (keypadScreen === 'in_call') {
      if (call.dtmfBuffer.length > 0) {
        set((s) => ({ call: { ...s.call, dtmfBuffer: s.call.dtmfBuffer.slice(0, -1) } }));
      }
      return;
    }
    if (keypadScreen === 'incoming' || keypadScreen === 'calling' || call.status !== 'idle') {
      get().pressEnd();
      return;
    }
    if (keypadScreen === 'home') {
      set({ keypadScreen: 'dialer' });
    } else if (keypadScreen === 'dialer') {
      if (dialed.length > 0) set({ dialed: dialed.slice(0, -1) });
      else set({ keypadScreen: 'home' });
    } else if (keypadScreen === 'inbox') {
      set({ keypadScreen: 'menu' });
    } else if (keypadScreen === 'message') {
      set({ keypadScreen: 'inbox' });
    } else if (keypadScreen === 'reply') {
      if (replyText.length > 0) set({ replyText: replyText.slice(0, -1) });
      else set({ keypadScreen: 'message' });
    } else {
      set({ keypadScreen: 'home' });
    }
  },

  pressCall: async () => {
    const { soundEnabled, dialed, keypadScreen, mode, call, simPhone } = get();
    playClick(soundEnabled);

    // Answer incoming callback
    if (call.status === 'incoming' && call.callId !== null) {
      stopRing();
      try {
        const step = await answerCall(call.callId);
        applyStep(step, set, get);
      } catch {
        set({ backendOnline: false });
      }
      return;
    }

    // Submit buffered digits if in call
    if (call.status === 'active' && call.dtmfBuffer.length > 0) {
      await get().submitDtmfBuffer();
      return;
    }

    if (mode === 'keypad' && keypadScreen === 'home' && !dialed) {
      set({ keypadScreen: 'dialer' });
      return;
    }
    if (!dialed) return;

    set((s) => ({
      keypadScreen: 'calling',
      call: {
        ...IDLE_CALL,
        status: 'dialing',
        remoteNumber: dialed,
        step: 'dialing',
        promptText: `Dialing ${dialed}…`,
      },
      transcript: [
        ...s.transcript,
        { id: `${Date.now()}-dial`, who: 'worker', text: `Dialed ${dialed}`, time: nowTime() },
      ],
    }));

    try {
      const res = await createCall(simPhone, dialed, get().callMode);
      if (res.behaviour === 'unknown_number' || res.call_id === null) {
        set((s) => ({
          keypadScreen: 'home',
          call: { ...IDLE_CALL },
          transcript: [
            ...s.transcript,
            {
              id: `${Date.now()}-unk`,
              who: 'system',
              text: `Unknown number ${dialed}. Try ${KAAMLINE_NUMBER}.`,
              time: nowTime(),
            },
          ],
        }));
        return;
      }

      if (res.behaviour === 'callback') {
        const cbId = res.call_id;
        set((s) => ({
          call: {
            ...s.call,
            callId: cbId,
            promptText: 'Ringing twice… disconnecting… Kaam Line is calling you back!',
          },
          transcript: [
            ...s.transcript,
            {
              id: `${Date.now()}-cb`,
              who: 'system',
              text: 'Missed call registered. Kaam Line is calling back…',
              time: nowTime(),
            },
          ],
        }));
        window.setTimeout(() => {
          const cur = get().call;
          if (cur.callId === cbId && cur.status === 'dialing') {
            startRing(get().soundEnabled);
            set((s) => ({
              keypadScreen: 'incoming',
              call: {
                ...s.call,
                status: 'incoming',
                remoteNumber: KAAMLINE_NUMBER,
                step: 'incoming',
                promptText: 'Kaam Line is calling you back',
              },
            }));
          }
        }, 900);
        return;
      }

      // behaviour === 'connect'
      const step = await answerCall(res.call_id);
      applyStep(step, set, get);
    } catch {
      set((s) => ({
        backendOnline: false,
        keypadScreen: 'home',
        call: { ...IDLE_CALL },
        transcript: [
          ...s.transcript,
          { id: `${Date.now()}-err`, who: 'system', text: 'Call failed (backend offline?)', time: nowTime() },
        ],
      }));
    }
  },

  pressEnd: async () => {
    const { soundEnabled, call } = get();
    playClick(soundEnabled);
    stopRing();
    stopPromptAudio();
    clearSilenceTimer();

    if (call.status !== 'idle') {
      const cid = call.callId;
      set((s) => ({
        keypadScreen: 'home',
        call: { ...IDLE_CALL },
        transcript: [
          ...s.transcript,
          { id: `${Date.now()}-end`, who: 'system', text: 'Call ended.', time: nowTime() },
          ...(call.remoteNumber && call.remoteNumber !== KAAMLINE_NUMBER
            ? [{ id: `${Date.now()}-fake`, who: 'system' as const, time: nowTime(),
                text: `That was not Kaam Line. Kaam Line only calls from ${KAAMLINE_NUMBER} and never asks for money or an OTP. `
                  + `To report ${call.remoteNumber}, call ${KAAMLINE_NUMBER} and press 8 (report a fake call or SMS).` }]
            : []),
        ],
      }));
      if (cid !== null && !call.ended) {
        hangupCall(cid).catch(() => {});
      }
      return;
    }

    set({ keypadScreen: 'home', smartApp: 'home' });
  },

  openSmartApp: (smartApp) => {
    playClick(get().soundEnabled);
    set({ smartApp });
    if (smartApp === 'messages') get().loadMessages();
  },

  addTranscript: (who, text) =>
    set((s) => ({
      transcript: [
        ...s.transcript,
        { id: `${Date.now()}-${Math.random()}`, who, text, time: nowTime() },
      ],
    })),

  clearTranscript: () =>
    set({
      transcript: [
        { id: `${Date.now()}-clr`, who: 'system', text: 'Transcript cleared.', time: nowTime() },
      ],
    }),

  pollState: async () => {
    const { simPhone, call, soundEnabled } = get();
    try {
      const state = await fetchPhoneState(simPhone);
      const next: Partial<PhoneStore> = {
        unreadCount: state.unread_count,
        registered: state.registered,
        backendOnline: true,
      };
      if (state.ringing_call && call.status === 'idle') {
        startRing(soundEnabled);
        const isScam = state.ringing_call.purpose === 'scam_demo';
        const isReminder = state.ringing_call.purpose === 'job_reminder' || state.ringing_call.purpose === 'followup';
        next.keypadScreen = 'incoming';
        next.call = {
          ...IDLE_CALL,
          callId: state.ringing_call.id,
          status: 'incoming',
          remoteNumber: isScam ? '+919999888777' : KAAMLINE_NUMBER,
          step: 'incoming',
          promptText: isScam
            ? 'Unknown +919999888777 calling…'
            : isReminder
              ? 'Kaam Line Job Reminder calling…'
              : 'Kaam Line is calling you back',
        };
      }
      set(next);
      if (state.unread_count > 0 && (get().smartApp === 'messages' || get().keypadScreen === 'inbox')) {
        get().loadMessages();
      }
      // Stand-in for the server's scheduler: an SMS left unanswered for the chosen time gets a reminder call.
      if (state.registered && call.status === 'idle' && Date.now() - lastReminderCheck > 10000) {
        lastReminderCheck = Date.now();
        const { reminderDelaySec } = get();
        runRemindersDemo(simPhone, reminderDelaySec)
          .then((res) => {
            if (res.triggered > 0) get().addTranscript('system', 'No reply to the SMS in time: Kaam Line is calling.');
          })
          .catch(() => {});
      }
    } catch {
      set({ backendOnline: false });
    }
  },

  loadMessages: async () => {
    const { simPhone } = get();
    set({ messagesLoading: true });
    try {
      const msgs = await fetchMessages(simPhone);
      for (const m of msgs) {
        if (m.direction !== 'out' || transcribedSms.has(m.id)) continue;
        transcribedSms.add(m.id);
        if (m.created_at && new Date(m.created_at).getTime() >= pageOpenedAt - 5000) {
          smsEntry(set, 'agent', `SMS from ${m.sender || 'Kaam Line'}: `, m.body, String(m.id));
        }
      }
      set((s) => ({
        messages: msgs,
        unreadCount: 0,
        messagesLoading: false,
        backendOnline: true,
        inboxIndex: msgs.length === 0 ? 0 : Math.min(s.inboxIndex, msgs.length - 1),
      }));
    } catch {
      set({ messagesLoading: false, backendOnline: false });
    }
  },

  sendSmsReply: async (body: string) => {
    const trimmed = body.trim();
    if (!trimmed) return;
    const { simPhone } = get();
    try {
      const res = await sendInboundSms(simPhone, trimmed);
      smsEntry(set, 'worker', 'SMS sent: ', trimmed, `in-${res.message.id}`);
      if (res.reply) {
        transcribedSms.add(res.reply.id);
        smsEntry(set, 'agent', 'Auto-reply: ', res.reply.body, `out-${res.reply.id}`);
      }
      set((s) => {
        const nextMsgs = [...s.messages, res.message, ...(res.reply ? [res.reply] : [])];
        return {
          messages: nextMsgs,
          inboxIndex: nextMsgs.length - 1,
          keypadScreen: s.mode === 'keypad' ? 'message' : s.keypadScreen,
          backendOnline: true,
        };
      });
    } catch {
      set({ backendOnline: false });
    }
  },

  submitDtmfBuffer: async () => {
    const { call } = get();
    if (call.callId === null || !call.dtmfBuffer || call.submitting) return;
    const digits = call.dtmfBuffer;
    set((s) => ({
      call: { ...s.call, dtmfBuffer: '', submitting: true },
      transcript: [
        ...s.transcript,
        { id: `${Date.now()}-dtmf`, who: 'worker', text: `Pressed ${digits}`, time: nowTime() },
      ],
    }));
    try {
      const step = await sendCallInput(call.callId, { digit: digits });
      applyStep(step, set, get);
    } catch {
      set((s) => ({ backendOnline: false, call: { ...s.call, submitting: false } }));
    }
  },

  triggerFollowupsDemo: async () => {
    try {
      const res = await runFollowupsDemo();
      get().addTranscript('system', `Follow-ups triggered: ${res.triggered}`);
      await get().pollState();
    } catch {
      set({ backendOnline: false });
    }
  },

  triggerRemindersDemo: async (immediate = false) => {
    const { simPhone, reminderDelaySec } = get();
    try {
      const res = await runRemindersDemo(simPhone, immediate ? 0 : reminderDelaySec);
      get().addTranscript('system', res.triggered > 0
        ? 'Reminder call ringing: the SMS was not answered.'
        : 'No unanswered job or scheme SMS for this number yet.');
      await get().pollState();
    } catch {
      set({ backendOnline: false });
    }
  },

  sendScheme: async () => {
    const { simPhone } = get();
    try {
      const res = await sendSchemeDemo(simPhone);
      get().addTranscript('system', res.sent
        ? 'Government scheme SMS sent. If there is no reply, "Reminder call" rings about it.'
        : 'This worker has had every scheme that fits their work.');
      await get().pollState();
      if (get().keypadScreen === 'inbox' || get().smartApp === 'messages') await get().loadMessages();
    } catch {
      get().addTranscript('system', 'Register this number first: schemes are chosen by the work they do.');
    }
  },

  triggerScam: async (type: 'sms' | 'call') => {
    const { simPhone } = get();
    try {
      const res = await triggerScamDemo(simPhone, type);
      get().addTranscript(
        'system',
        type === 'call'
          ? `A call from an unknown number, ${res.suspect_number}, pretending to be Kaam Line.`
          : `An SMS from an unknown number, ${res.suspect_number}, pretending to be Kaam Line.`
      );
      await get().pollState();
      if (type === 'sms' && (get().keypadScreen === 'inbox' || get().smartApp === 'messages')) {
        await get().loadMessages();
      }
    } catch {
      set({ backendOnline: false });
    }
  },

  submitSpeechText: async (text: string) => {
    const { call } = get();
    if (call.callId === null || call.submitting) return;
    set((s) => ({ call: { ...s.call, submitting: true } }));
    try {
      const step = await sendCallInput(call.callId, { text });
      if (step.ignored) return listenAgain(set, get);
      applyStep(step, set, get);
    } catch {
      set((s) => ({ backendOnline: false, call: { ...s.call, submitting: false } }));
    }
  },

  submitSpeechAudio: async (audio: Blob, fallbackText?: string) => {
    const { call } = get();
    if (call.callId === null || call.submitting) return;
    if (audio.size === 0 && !fallbackText?.trim()) {
      get().addTranscript('system', 'No audio captured — check browser mic permission or type your reply.');
      return;
    }
    set((s) => ({ call: { ...s.call, submitting: true } }));
    try {
      const step = await sendCallInput(call.callId, { audio, text: fallbackText });
      if (step.ignored) return listenAgain(set, get);
      applyStep(step, set, get);
    } catch {
      set((s) => ({ backendOnline: false, call: { ...s.call, submitting: false } }));
    }
  },
}));

export function useCall() {
  return usePhoneStore(
    useShallow((s) => ({
      call: s.call,
      dialed: s.dialed,
      pressDigit: s.pressDigit,
      backspaceDialed: s.backspaceDialed,
      clearDialed: s.clearDialed,
      pressCall: s.pressCall,
      pressEnd: s.pressEnd,
      submitSpeechText: s.submitSpeechText,
      submitSpeechAudio: s.submitSpeechAudio,
      submitDtmfBuffer: s.submitDtmfBuffer,
    }))
  );
}

export function useMessages() {
  return usePhoneStore(
    useShallow((s) => ({
      messages: s.messages,
      messagesLoading: s.messagesLoading,
      unreadCount: s.unreadCount,
      simPhone: s.simPhone,
      loadMessages: s.loadMessages,
      sendSmsReply: s.sendSmsReply,
    }))
  );
}
