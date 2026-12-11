# Step 2: Local Text-to-Speech (TTS) Service

## Objective
Run an open-source, multi-language TTS HTTP service on port `8002` that converts Kaam Line prompts into 16 kHz WAV audio across all 11 languages.

## Model Choice
- **Primary (all 11 languages)**: AI4Bharat `indic-parler-tts` (natural Indian voices across `hi`, `en`, `bn`, `ta`, `te`, `kn`, `ml`, `mr`, `gu`, `pa`, `or`).
- **Lightweight CPU alternative**: Meta `facebook/mms-tts-*` per language + `Piper` for `en-IN`/`hi-IN`.

## Tasks
1. **Create TTS service** (`voice-pipeline/tts_server.py`) with FastAPI.
2. **Expose `POST /tts`**:
   - Input JSON: `{"text": "...", "language_code": "hi-IN", "speaker": "priya"}`.
   - Output: `audio/wav` bytes (or `{"audio_base64": "..."}` matching our `sarvam.py` decoder).
3. **Pre-warm static prompts**:
   - Run a warm-up script over all fixed prompts in `ivr.py` (`language`, `consent`, `age`, `name`, `address`, `pincode`, `work`, `distance`, `wage`, `safety_word`, `menu`, `followup_wage`).
   - Store resulting WAVs in `backend/.tts_cache/` keyed by SHA-256 of `(text, lang, speaker, model)` so repeated calls cost 0 ms compute.
4. **Verify**:
   - Call `POST /tts` for `hi-IN`, `en-IN`, `bn-IN`, `ta-IN`, `pa-IN` and play the generated WAV files.
