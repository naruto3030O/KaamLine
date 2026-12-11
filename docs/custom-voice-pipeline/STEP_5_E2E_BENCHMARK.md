# Step 5: End-to-End Verification & Demo Strategy

## Objective
Verify the custom pipeline end-to-end across all 11 languages, confirm fallback behavior, and keep both demo and production modes battle-tested.

## Checklist
1. **Run full backend test suite**:
   - `pytest -v` (all existing 16+ tests + new `test_b_custom_pipeline.py` pass).
2. **End-to-end voice registration drill (`SPEECH_MODE=custom`)**:
   - Start `stt_server.py` (8001), `tts_server.py` (8002), `uvicorn` (8000), and `phone-sim` (5174).
   - Dial `18000000000` with a new number → answer callback → register by voice in Hindi (`hi-IN`) and at least one regional language (`bn-IN` or `pa-IN`).
   - Verify worker reaches `status = 'active'` and receives `registered` SMS.
3. **Failure / fallback drill**:
   - Stop `tts_server.py` mid-call → confirm `phone-sim` falls back to browser `speechSynthesis` with no error.
   - Stop `stt_server.py` mid-call → confirm `ivr.py` retries and allows DTMF/mock fallback without dropping the call.
4. **Demo vs Production switch**:
   - **Hackathon Demo**: `SPEECH_MODE=sarvam` + pre-warmed `.tts_cache/` (lowest laptop load).
   - **Self-Hosted Production**: `SPEECH_MODE=custom` (zero external API dependency).
