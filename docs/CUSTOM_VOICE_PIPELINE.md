# Custom Self-Hosted Voice & NLU Pipeline (`SPEECH_MODE=custom`)

This document describes how to run **Kaam Line** with a fully self-hosted, open-source speech and answer-generation pipeline across all 11 supported Indian languages, with zero vendor lock-in.

---

## 1. Why a Custom Pluggable Pipeline?

- **Full control over domain vocabulary**: Fine-tune or prompt STT for local village names, district names, and trade terms (*mistri*, *beldar*, *halwai*, *pashupalan*).
- **Zero per-minute API cost**: Eliminate cloud STT/TTS usage limits in production or on-premise deployments.
- **Deterministic safety guardrails**: Keep consent, 18+ age checks, secret safety words, scam shield, and database writes inside `backend/app/services/ivr.py` so an LLM can never hallucinate or bypass safety rules.

---

## 2. Architecture Overview

```text
Worker Voice (WebM / WAV)
   │
   ▼  [1] STT (Speech-to-Text)
   │      faster-whisper (large-v3-turbo) or AI4Bharat IndicConformer
   │
   ▼  [2] NLU & Answer Engine (Optional / Guardrailed)
   │      Qwen 2.5 (3B/7B) or Gemma 2/3 (4B/9B) via Ollama
   │      -> Extracts structured slots (name, village, category, wage)
   │      -> Answers open worker questions in their chosen language
   │
   ▼  [3] Deterministic IVR State Machine (backend/app/services/ivr.py)
   │      -> Enforces consent, 18+ check, PIN validation, safety word, DB writes
   │
   ▼  [4] TTS (Text-to-Speech + SHA-256 Disk Cache)
   │      AI4Bharat indic-parler-tts (or Meta MMS-TTS / Piper)
   │      -> Cached in backend/.tts_cache/<sha256>.wav
   │
Worker Hears Response (or falls back to Browser Speech / DTMF Keypad)
```

---

## 3. Recommended Open-Source Models (11 Languages)

Target languages (from `docs/CONTRACT.md`):
`hi-IN`, `en-IN`, `bn-IN`, `ta-IN`, `te-IN`, `kn-IN`, `ml-IN`, `mr-IN`, `gu-IN`, `pa-IN`, `od-IN`.

### Stage 1: Speech-to-Text (STT — Ears)
| Model | Strengths | Best For |
|---|---|---|
| **`faster-whisper` (`whisper-large-v3-turbo`)** | Fast inference (CTranslate2), strong Hinglish & multilingual support, supports `initial_prompt` for local vocabulary | Single model covering all 11 languages + English |
| **AI4Bharat `IndicConformer` / `IndicWhisper`** | Trained specifically on Indian accents and noisy telephony audio | Rural dialects and low-bandwidth audio |

### Stage 2: NLU & Answer Generation (Brain)
| Model (via Ollama / vLLM) | Strengths | Role in Pipeline |
|---|---|---|
| **`Qwen 2.5` (3B / 7B Instruct)** | Strong multilingual Indic script understanding and reliable JSON output | Single-utterance slot extraction & short Q&A |
| **`Gemma 2 / 3` (4B / 9B)** | Fast on consumer GPUs / Apple Silicon, good instruction following | Conversational clarification & translation |
| **AI4Bharat `Airavata` / `Navarasa`** | Instruction-tuned specifically for Hindi and Indian languages | Hindi-first and regional Q&A |

**NLU Prompt Contract (Strict JSON):**
When the worker speaks a full sentence (e.g. *"Main Raju hoon Rampur se, mistri ka kaam 500 rupaye"*), the NLU extracts only structured fields:
```json
{
  "intent": "register_details",
  "name": "Raju",
  "address_text": "Rampur",
  "categories": ["construction"],
  "min_daily_wage": 500
}
```
The IVR state machine still reads these values back to the worker for **explicit `1 = confirm` / `2 = say again`**, preserving consent and accuracy.

### Stage 3: Text-to-Speech (TTS — Mouth)
| Model | Coverage | Notes |
|---|---|---|
| **AI4Bharat `indic-parler-tts`** *(Recommended)* | All 10 Indian languages + English | Natural multi-speaker Indian voices in one unified model |
| **Meta `MMS-TTS` (`facebook/mms-tts-*`)** | Per-language VITS models (`hin`, `ben`, `tam`, `tel`, `kan`, `mal`, `mar`, `guj`, `pan`, `ory`) | Very lightweight; runs fast on CPU |
| **Piper TTS** | `en-IN`, `hi-IN` | Ultra-low-latency CPU fallback |

---

## 4. Integration into `KaamLine`

Because all speech calls go through `backend/app/services/sarvam.py` (`tts()`, `stt()`, `translate_text()`), **no changes are required** in `phone-sim/`, `ivr.py`, `sms.py`, or the database schema.

### Environment Variables (`.env`)
```env
SPEECH_MODE=custom          # mock | sarvam | custom
LOCAL_STT_URL=http://localhost:8001/stt
LOCAL_TTS_URL=http://localhost:8002/tts
LOCAL_LLM_URL=http://localhost:11434/api/generate
LOCAL_LLM_MODEL=qwen2.5:3b
```

### Provider Routing (`backend/app/services/sarvam.py`)
- `tts(text, lang, speaker)`:
  1. Checks `backend/.tts_cache/<sha256>.wav` first (shared across `sarvam` and `custom` modes).
  2. On cache miss, routes to `LOCAL_TTS_URL` when `SPEECH_MODE=custom`, or Sarvam `bulbul:v3` when `SPEECH_MODE=sarvam`.
  3. Saves the returned WAV to `.tts_cache/` and returns `/api/phone/audio/<key>`.
- `stt(audio_bytes, lang, filename, content_type)`:
  1. Keeps audio bytes in memory only (deleted immediately after transcription).
  2. Routes to `LOCAL_STT_URL` when `SPEECH_MODE=custom`, or Sarvam `saaras:v3` when `SPEECH_MODE=sarvam`.
- `translate_text(text, source_lang, target_lang)`:
  1. Uses `LOCAL_LLM_URL` when `SPEECH_MODE=custom`, or Sarvam `/translate` when `SPEECH_MODE=sarvam`.

---

## 5. Safety & Fallback Guarantees

1. **Never send `safety_word` to an external LLM or transcript panel**: The secret safety word is stored in `workers.safety_word` and spoken only on outbound Kaam Line calls.
2. **Graceful degradation (never a dead call)**:
   - If `LOCAL_TTS_URL` or Sarvam TTS is unreachable → returns `None` → `phone-sim` plays via browser `window.speechSynthesis`.
   - If `LOCAL_STT_URL` or Sarvam STT fails → returns `""` → `ivr.py` asks to repeat (up to 2 retries) or accepts DTMF keypad input.
3. **Consent before sharing**: Worker details are shared with an employer only after `ConsentLog` (`purpose = 'share_with_employer'`) is recorded via `1` on SMS or voice call.

---

## 6. Demo vs. Production Recommendation

- **Live Hackathon Demo**: Run `SPEECH_MODE=sarvam` with pre-warmed `.tts_cache/` for fast latency, low laptop RAM/CPU usage, and crisp 11-language voices.
- **Self-Hosted / On-Premise Production**: Switch `.env` to `SPEECH_MODE=custom` with `faster-whisper` + `Qwen 2.5` + `indic-parler-tts` behind the exact same backend interface.
