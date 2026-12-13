const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) || 'http://localhost:8000';
const SIM_KEY = (import.meta.env.VITE_SIM_KEY as string | undefined) || 'dev-sim-key';

export interface ApiPhoneState {
  ringing_call: { id: number; purpose: string; direction: string } | null;
  unread_count: number;
  registered: boolean;
}

export interface ApiPhoneMessage {
  id: number;
  direction: 'in' | 'out';
  sender: string;
  body: string;
  template: string | null;
  language: string | null;
  read_at: string | null;
  created_at: string | null;
}

export interface IvrStep {
  call_id: number;
  step: string;
  language?: string;
  prompt_text: string;
  audio_url: string | null;
  expect: 'dtmf' | 'speech' | 'none';
  max_digits: number;
  max_seconds: number;
  transcript: string | null;
  ended: boolean;
  /** Voice was unclear (silence, noise or echo): the call says nothing and listens again. */
  ignored?: boolean;
}

async function phoneFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = init?.body instanceof FormData;
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(isForm ? {} : { 'Content-Type': 'application/json' }),
      'X-Sim-Key': SIM_KEY,
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const errText = await res.text().catch(() => res.statusText);
    throw new Error(`API ${res.status}: ${errText}`);
  }
  return (await res.json()) as T;
}

export function fetchPhoneState(phone: string): Promise<ApiPhoneState> {
  return phoneFetch<ApiPhoneState>(`/api/phone/${encodeURIComponent(phone)}/state`);
}

export function fetchMessages(phone: string): Promise<ApiPhoneMessage[]> {
  return phoneFetch<ApiPhoneMessage[]>(`/api/phone/${encodeURIComponent(phone)}/messages`);
}

export function sendInboundSms(
  phone: string,
  body: string
): Promise<{ message: ApiPhoneMessage; reply: ApiPhoneMessage | null }> {
  return phoneFetch(`/api/phone/${encodeURIComponent(phone)}/messages`, {
    method: 'POST',
    body: JSON.stringify({ body }),
  });
}

export function createCall(
  from: string,
  to: string,
  mode?: 'ai' | 'ivr'
): Promise<{ call_id: number | null; behaviour: 'callback' | 'connect' | 'unknown_number' }> {
  return phoneFetch('/api/phone/calls', {
    method: 'POST',
    body: JSON.stringify({ from, to, ...(mode === 'ai' ? { mode: 'ai' } : {}) }),
  });
}

export function answerCall(callId: number): Promise<IvrStep> {
  return phoneFetch(`/api/phone/calls/${callId}/answer`, { method: 'POST' });
}

export function sendCallInput(
  callId: number,
  payload: { digit?: string; text?: string; audio?: Blob; silence?: boolean }
): Promise<IvrStep> {
  const form = new FormData();
  if (payload.digit !== undefined) form.append('digit', payload.digit);
  if (payload.text !== undefined) form.append('text', payload.text);
  if (payload.silence) form.append('silence', 'true');
  if (payload.audio !== undefined) {
    const ext = payload.audio.type.includes('wav')
      ? 'wav'
      : payload.audio.type.includes('mp4')
        ? 'mp4'
        : 'webm';
    form.append('audio', payload.audio, `speech.${ext}`);
  }
  return phoneFetch(`/api/phone/calls/${callId}/input`, {
    method: 'POST',
    body: form,
  });
}

export function hangupCall(callId: number): Promise<{ status: string }> {
  return phoneFetch(`/api/phone/calls/${callId}/hangup`, { method: 'POST' });
}

export function runFollowupsDemo(): Promise<{ triggered: number }> {
  return phoneFetch('/api/phone/demo/run-followups', {
    method: 'POST',
    body: JSON.stringify({}),
  });
}

export function runRemindersDemo(
  phone: string,
  delaySeconds: number
): Promise<{ triggered: number }> {
  return phoneFetch('/api/phone/demo/run-reminders', {
    method: 'POST',
    body: JSON.stringify({ phone, delay_seconds: delaySeconds }),
  });
}

/** Added by A: send this worker the next government scheme that fits their work. */
export function sendSchemeDemo(phone: string): Promise<{ sent: boolean; scheme: string | null }> {
  return phoneFetch('/api/phone/demo/send-scheme', {
    method: 'POST',
    body: JSON.stringify({ phone }),
  });
}

export function triggerScamDemo(
  phone: string,
  type: 'sms' | 'call'
): Promise<{ type: string; suspect_number: string; call_id?: number; message_id?: number }> {
  return phoneFetch('/api/phone/demo/scam', {
    method: 'POST',
    body: JSON.stringify({ phone, type }),
  });
}

export function translateToEnglish(
  text: string,
  sourceLang: string
): Promise<{ english: string }> {
  return phoneFetch('/api/phone/translate', {
    method: 'POST',
    body: JSON.stringify({ text, source_lang: sourceLang }),
  });
}
