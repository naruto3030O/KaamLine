# Step 1: Local Speech-to-Text (STT) Service

## Objective
Run an open-source, self-hosted STT HTTP service on port `8001` that accepts `multipart/form-data` WebM/WAV audio from Kaam Line and returns transcribed text.

## Model Choice
- **Primary**: `faster-whisper` (`Systran/faster-whisper-large-v3-turbo`) — fast CTranslate2 inference, supports all 11 contract languages + Hinglish.
- **Alternative (rural accents)**: AI4Bharat `IndicConformer` / `IndicWhisper`.

## Tasks
1. **Create service folder** (e.g. `voice-pipeline/stt_server.py`) with FastAPI + `faster-whisper`.
2. **Expose `POST /stt`**:
   - Input: `file` (audio bytes, WebM/WAV/MP3), `language_code` (e.g. `hi-IN`, `bn-IN`, `en-IN`).
   - Map BCP-47 (`hi-IN` → `hi`, `bn-IN` → `bn`, etc.).
   - Pass an `initial_prompt` containing common rural/trade vocabulary (*Rampur, mistri, beldar, silai, kheti, rupaye*).
   - Output: `{"transcript": "...", "language": "hi", "duration_ms": 420}`.
3. **Memory-only handling**: Read `file` into memory / `io.BytesIO` (or temp buffer deleted immediately in `finally`) so worker audio is never retained on disk.
4. **Verify**:
   - Send a 3-second Hindi WebM recording via `curl -F file=@sample.webm -F language_code=hi-IN http://localhost:8001/stt`.
   - Confirm latency < 2s and accurate Hindi/Hinglish output.
