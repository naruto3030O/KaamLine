import { useRef, useState } from 'react';
import { Mic, Send, Square } from 'lucide-react';
import { startMicRecording, stopPromptAudio, type ActiveRecording } from '../audio/voice';
import { clearSilenceTimer, usePhoneStore } from '../store/phoneStore';

/**
 * Under the phone, only while the call waits for the worker to speak: talk into the microphone,
 * or type what the worker would say.
 */
export function SpeechAnswer() {
  const { call, addTranscript, submitSpeechText, submitSpeechAudio } = usePhoneStore();
  const [text, setText] = useState('');
  const [recording, setRecording] = useState(false);
  const recRef = useRef<ActiveRecording | null>(null);

  if (!(call.status === 'active' && !call.ended && call.expect === 'speech')) return null;

  const toggleRecord = async () => {
    if (recording && recRef.current) {
      const res = await recRef.current.stop();
      recRef.current = null;
      setRecording(false);
      await submitSpeechAudio(res.blob, res.transcript || text);
      setText('');
      return;
    }
    try {
      stopPromptAudio(); // the worker can cut in at any time
      clearSilenceTimer();
      setRecording(true);
      setText('');
      recRef.current = await startMicRecording(10, call.language, (live) => setText(live), async (res) => {
        recRef.current = null;
        setRecording(false);
        await submitSpeechAudio(res.blob, res.transcript);
        setText('');
      });
    } catch (err) {
      setRecording(false);
      addTranscript('system', err instanceof Error ? err.message : 'Microphone not available');
    }
  };

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (text.trim()) { submitSpeechText(text); setText(''); } }}
      className="kl-card mt-5 flex w-full max-w-[22rem] items-center gap-2 p-2"
      aria-label="Answer as the worker"
    >
      <button type="button" onClick={toggleRecord} aria-label={recording ? 'Stop and send' : 'Speak'}
        className={`grid h-11 w-11 shrink-0 cursor-pointer place-items-center rounded-full text-white transition ${recording
          ? 'animate-pulse bg-[var(--kl-coral)]' : 'bg-[var(--kl-accent)] hover:brightness-110'}`}>
        {recording ? <Square className="h-4 w-4" aria-hidden /> : <Mic className="h-5 w-5" aria-hidden />}
      </button>
      <input value={text} onChange={(e) => { clearSilenceTimer(); setText(e.target.value); }} aria-label="What the worker says"
        placeholder={recording ? 'Listening… tap the square to send' : 'Speak, or type the answer'}
        className="min-h-11 min-w-0 flex-1 bg-transparent px-1 text-sm text-[var(--kl-ink)] outline-none placeholder:text-[var(--kl-muted)]/70" />
      <button type="submit" aria-label="Send the answer" disabled={!text.trim()}
        className="grid h-11 w-11 shrink-0 cursor-pointer place-items-center rounded-full text-[var(--kl-accent)] transition hover:bg-[var(--kl-accent)]/8 disabled:cursor-not-allowed disabled:opacity-40">
        <Send className="h-4 w-4" aria-hidden />
      </button>
    </form>
  );
}
