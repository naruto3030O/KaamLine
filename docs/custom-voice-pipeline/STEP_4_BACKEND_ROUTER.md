# Step 4: Backend Provider Routing (`SPEECH_MODE=custom`)

## Objective
Route `tts()`, `stt()`, and `translate_text()` cleanly between `mock`, `sarvam`, and `custom` without modifying `phone-sim/`, `ivr.py`, or `db/`.

## Tasks
1. **Add config settings** (when agreed in `CONTRACT.md` / `core/config.py`, or read via `os.getenv` in `sarvam.py` to keep shared files untouched):
   - `LOCAL_STT_URL=http://localhost:8001/stt`
   - `LOCAL_TTS_URL=http://localhost:8002/tts`
   - `LOCAL_LLM_URL=http://localhost:11434/api/generate`
   - `LOCAL_LLM_MODEL=qwen2.5:3b`
2. **Update `backend/app/services/sarvam.py`**:
   - In `tts()`: check `.tts_cache/` first; if `SPEECH_MODE == "custom"`, POST to `LOCAL_TTS_URL` and cache WAV to `.tts_cache/`.
   - In `stt()`: if `SPEECH_MODE == "custom"`, POST multipart audio to `LOCAL_STT_URL` and return `transcript`.
   - In `translate_text()`: if `SPEECH_MODE == "custom"`, call `LOCAL_LLM_URL` for translation.
3. **Write pytest unit tests** (`backend/tests/test_b_custom_pipeline.py`):
   - Mock `httpx.post` for `LOCAL_STT_URL` and `LOCAL_TTS_URL`.
   - Verify `.tts_cache/` hit/miss behavior, `SPEECH_MODE=custom` routing, and graceful fallback when local servers are down.
