// TTS playback (cached Sarvam WAV or browser speechSynthesis fallback) and MediaRecorder mic capture.

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) || 'http://localhost:8000';
const SIM_KEY = (import.meta.env.VITE_SIM_KEY as string | undefined) || 'dev-sim-key';

let activeAudio: HTMLAudioElement | null = null;
let activeObjectUrl: string | null = null;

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
        await activeAudio.play();
        return;
      }
    } catch {
      // Fall back to browser SpeechSynthesis
    }
  }

  if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = lang || 'hi-IN';
    utter.rate = 0.95;
    window.speechSynthesis.speak(utter);
  }
}

export interface ActiveRecording {
  stop: () => Promise<Blob>;
}

export async function startMicRecording(
  maxSeconds = 10,
  onAutoStop?: (blob: Blob) => void
): Promise<ActiveRecording> {
  if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
    throw new Error('Microphone unavailable (requires localhost or HTTPS)');
  }

  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
    ? 'audio/webm;codecs=opus'
    : 'audio/webm';
  const recorder = new MediaRecorder(stream, { mimeType });
  const chunks: BlobPart[] = [];

  recorder.ondataavailable = (ev) => {
    if (ev.data.size > 0) chunks.push(ev.data);
  };

  let stopped = false;
  let timer: number | null = null;

  const stop = (): Promise<Blob> =>
    new Promise((resolve) => {
      if (stopped) {
        resolve(new Blob(chunks, { type: mimeType }));
        return;
      }
      stopped = true;
      if (timer !== null) clearTimeout(timer);
      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        resolve(new Blob(chunks, { type: mimeType }));
      };
      if (recorder.state !== 'inactive') {
        recorder.stop();
      } else {
        stream.getTracks().forEach((t) => t.stop());
        resolve(new Blob(chunks, { type: mimeType }));
      }
    });

  recorder.start();
  timer = window.setTimeout(async () => {
    const blob = await stop();
    onAutoStop?.(blob);
  }, maxSeconds * 1000);

  return { stop };
}
