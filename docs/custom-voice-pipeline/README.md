# Custom Voice & NLU Pipeline — Step-by-Step Build Plan

This folder breaks down the implementation of the self-hosted, open-source voice and answer pipeline (`SPEECH_MODE=custom`) for **Kaam Line** across all 11 supported Indian languages.

## Roadmap

| Step | Document | Goal | Done When |
|---|---|---|---|
| **Step 1** | [STEP_1_LOCAL_STT.md](./STEP_1_LOCAL_STT.md) | Self-hosted STT server (`faster-whisper` / `IndicWhisper`) | `POST /stt` transcribes Hindi & English WebM audio locally |
| **Step 2** | [STEP_2_LOCAL_TTS.md](./STEP_2_LOCAL_TTS.md) | Self-hosted TTS server (`indic-parler-tts` / `MMS-TTS`) | `POST /tts` returns 16 kHz WAV for all 11 languages |
| **Step 3** | [STEP_3_NLU_ANSWERS.md](./STEP_3_NLU_ANSWERS.md) | Guardrailed NLU & Q&A via Ollama (`Qwen 2.5` / `Gemma`) | Single-sentence speech extracts `{name, address, category, wage}` JSON |
| **Step 4** | [STEP_4_BACKEND_ROUTER.md](./STEP_4_BACKEND_ROUTER.md) | Wire `SPEECH_MODE=custom` in `sarvam.py` + pytest suite | Backend switches cleanly between `mock`, `sarvam`, and `custom` |
| **Step 5** | [STEP_5_E2E_BENCHMARK.md](./STEP_5_E2E_BENCHMARK.md) | E2E verification, latency check, and fallback drill | Full registration + menu + follow-up passes offline with zero crashes |

## Guardrails (Non-Negotiable)
1. **No LLM writes to DB directly**: `backend/app/services/ivr.py` remains the deterministic source of truth for consent, 18+ check, PIN validation, and job application.
2. **Secret `safety_word` privacy**: Never send `workers.safety_word` to any LLM prompt, SMS, or UI transcript panel.
3. **Zero dead calls**: Any failure in local STT, TTS, or NLU must fall back to `.tts_cache/`, browser `speechSynthesis`, or DTMF keypad input.
