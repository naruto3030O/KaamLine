# Archived Conversational AI Voice Agent (`ai_chat`)

This folder preserves the multi-turn conversational Groq (`openai/gpt-oss-120b`) + Sarvam TTS voice agent (`ai_agent.py` and `test_b_ai_agent.py`) for future reference if we decide to switch back from the bounded number-based IVR.

## Contents
- `ai_agent.py`: Full multi-turn conversational state, real PostgreSQL job matching, consent-gated application, and safety word collection.
- `test_b_ai_agent.py`: End-to-end pytest for the multi-turn conversation flow.

## How to Re-enable
1. Copy `ai_agent.py` back to `backend/app/services/ai_agent.py` (it is also still wired in `ivr.py` via `mode="ai"`).
2. Set `callMode: 'ai'` in `phone-sim/src/store/phoneStore.ts` or toggle **AI Voice (120B)** in the Demo Panel.
