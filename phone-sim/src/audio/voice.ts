// TTS playback (cached WAV or browser speechSynthesis fallback) and MediaRecorder + SpeechRecognition mic capture.

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) || 'http://localhost:8000';
const SIM_KEY = (import.meta.env.VITE_SIM_KEY as string | undefined) || 'dev-sim-key';

let activeAudio: HTMLAudioElement | null = null;
let activeObjectUrl: string | null = null;

function cleanForSpeech(text: string, lang: string): string {
  let out = text
    .replace(/1800\s?1800/g, '1 8 0 0, 1 8 0 0')
    .replace(/₹\s?(\d+)/g, lang === 'hi-IN' ? '$1 रुपये' : '$1 rupees');
  if (lang === 'hi-IN') {
    out = out.replace(/#/g, ' हैश ').replace(/\*/g, ' स्टार ');
  } else {
    out = out.replace(/#/g, ' hash ').replace(/\*/g, ' star ');
  }
  return out.replace(/\s+/g, ' ').trim();
}

export function stopPromptAudio(): void {
  if (activeAudio) {
    activeAudio.pause();
    activeAudio = null;
  }
  if (activeObjectUrl) {
    URL.revokeObjectURL(activeObjectUrl);
    activeObjectUrl = null;
  }
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
}

export async function playPromptAudio(
  audioUrl: string | null,
  text: string,
  lang: string,
  enabled = true
): Promise<void> {
  stopPromptAudio();
  if (!enabled || !text) return;

  if (audioUrl) {
    try {
      const res = await fetch(`${API_BASE}${audioUrl}`, {
        headers: { 'X-Sim-Key': SIM_KEY },
      });
      if (res.ok) {
        const blob = await res.blob();
        activeObjectUrl = URL.createObjectURL(blob);
        activeAudio = new Audio(activeObjectUrl);
        const audioEl = activeAudio;
        await new Promise<void>((resolve) => {
          let done = false;
          const finish = () => {
            if (done) return;
            done = true;
            audioEl.onended = null;
            audioEl.onerror = null;
            resolve();
          };
          audioEl.onended = finish;
          audioEl.onerror = finish;
          audioEl.play().catch(finish);
        });
        return;
      }
    } catch {
      // Fall back to browser SpeechSynthesis
    }
  }

  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    const utter = new SpeechSynthesisUtterance(cleanForSpeech(text, lang));
    const targetLang = lang || 'hi-IN';
    utter.lang = targetLang;
    const voices = window.speechSynthesis.getVoices();
    const match =
      voices.find((v) => v.lang.toLowerCase() === targetLang.toLowerCase()) ||
      voices.find((v) => v.lang.toLowerCase().startsWith(targetLang.split('-')[0].toLowerCase()));
    if (match) utter.voice = match;
    utter.rate = 0.95;
    await new Promise<void>((resolve) => {
      utter.onend = () => resolve();
      utter.onerror = () => resolve();
      window.speechSynthesis.speak(utter);
    });
  }
}

export interface RecordingResult {
  blob: Blob;
  transcript: string;
}

export interface ActiveRecording {
  stop: () => Promise<RecordingResult>;
}

interface BrowserSpeechRec {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((ev: { error?: string }) => void) | null;
  start: () => void;
  stop: () => void;
}

async function blobToWav(blob: Blob): Promise<Blob> {
  if (blob.size === 0 || typeof AudioContext === 'undefined') return blob;
  try {
    const arr = await blob.arrayBuffer();
    const ctx = new AudioContext();
    const decoded = await ctx.decodeAudioData(arr);
    await ctx.close();

    const targetRate = 16000;
    const offline = new OfflineAudioContext(1, Math.ceil(decoded.duration * targetRate), targetRate);
    const src = offline.createBufferSource();
    src.buffer = decoded;
    src.connect(offline.destination);
    src.start(0);
    const rendered = await offline.startRendering();
    const samples = rendered.getChannelData(0);

    const wavBuf = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(wavBuf);
    const writeStr = (off: number, s: string) => {
      for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i));
    };
    writeStr(0, 'RIFF');
    view.setUint32(4, 36 + samples.length * 2, true);
    writeStr(8, 'WAVE');
    writeStr(12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, targetRate, true);
    view.setUint32(28, targetRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeStr(36, 'data');
    view.setUint32(40, samples.length * 2, true);
    let offset = 44;
    for (let i = 0; i < samples.length; i++) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      offset += 2;
    }
    return new Blob([wavBuf], { type: 'audio/wav' });
  } catch {
    return blob;
  }
}

export async function startMicRecording(
  maxSeconds = 10,
  lang = 'hi-IN',
  onTranscript?: (text: string) => void,
  onAutoStop?: (res: RecordingResult) => void
): Promise<ActiveRecording> {
  if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
    throw new Error('Microphone unavailable (requires localhost or HTTPS)');
  }

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  });
  const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'];
  const supported = candidates.find((t) => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(t));
  const recorder = supported ? new MediaRecorder(stream, { mimeType: supported }) : new MediaRecorder(stream);
  const mimeType = recorder.mimeType || supported || 'audio/webm';
  const chunks: BlobPart[] = [];

  recorder.ondataavailable = (ev) => {
    if (ev.data.size > 0) chunks.push(ev.data);
  };

  // Run browser SpeechRecognition alongside MediaRecorder so the input field fills automatically
  // even when server STT is in mock mode or offline.
  let liveTranscript = '';
  let speechRec: BrowserSpeechRec | null = null;
  const SpeechRecCtor =
    typeof window !== 'undefined'
      ? ((window as unknown as { SpeechRecognition?: new () => BrowserSpeechRec; webkitSpeechRecognition?: new () => BrowserSpeechRec }).SpeechRecognition ||
          (window as unknown as { webkitSpeechRecognition?: new () => BrowserSpeechRec }).webkitSpeechRecognition)
      : undefined;

  if (SpeechRecCtor) {
    try {
      speechRec = new SpeechRecCtor();
      speechRec.lang = lang || 'hi-IN';
      speechRec.interimResults = true;
      speechRec.continuous = true;
      speechRec.onresult = (ev) => {
        const parts: string[] = [];
        for (let i = 0; i < ev.results.length; i++) {
          const item = ev.results[i]?.[0]?.transcript;
          if (item) parts.push(item);
        }
        liveTranscript = parts.join(' ').trim();
        if (liveTranscript) onTranscript?.(liveTranscript);
      };
      speechRec.onerror = () => {};
      speechRec.start();
    } catch {
      speechRec = null;
    }
  }

  let stopped = false;
  let timer: number | null = null;

  const stop = (): Promise<RecordingResult> =>
    new Promise((resolve) => {
      const finish = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const raw = new Blob(chunks, { type: mimeType });
        const wav = await blobToWav(raw);
        resolve({ blob: wav, transcript: liveTranscript });
      };
      if (stopped) {
        finish();
        return;
      }
      stopped = true;
      if (timer !== null) clearTimeout(timer);
      try {
        speechRec?.stop();
      } catch {
        // ignore
      }
      recorder.onstop = () => {
        finish();
      };
      if (recorder.state !== 'inactive') {
        recorder.stop();
      } else {
        finish();
      }
    });

  recorder.start(250);
  timer = window.setTimeout(async () => {
    const res = await stop();
    onAutoStop?.(res);
  }, maxSeconds * 1000);

  return { stop };
}
