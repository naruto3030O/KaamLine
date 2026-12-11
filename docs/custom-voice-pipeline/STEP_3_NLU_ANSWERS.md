# Step 3: Guardrailed NLU & Answer Engine (Ollama)

## Objective
Add an optional smart NLU layer using a local LLM (`Qwen 2.5 3B/7B` or `Gemma 2/3 4B`) so workers can speak naturally in one sentence or ask clarifying questions during a call.

## Tasks
1. **Install & run Ollama locally**:
   - `ollama pull qwen2.5:3b` (or `gemma3:4b`).
   - Verify `POST http://localhost:11434/api/generate`.
2. **Create `backend/app/services/nlu.py`** (B-owned):
   - `extract_registration_slots(text: str, lang: str) -> dict`:
     - Prompts the LLM with strict JSON schema: `{name, address_text, categories, min_daily_wage}` using only the 11 contract categories (`farm`, `construction`, `factory`, `shop`, `delivery`, `driving`, `electrical`, `plumbing`, `tailoring`, `domestic`, `other`).
   - `answer_worker_question(question: str, lang: str, current_step: str) -> str`:
     - Answers short questions (e.g., *"Is Kaam Line free?"*) in `lang` (max 2 short sentences) and appends the current IVR step prompt.
3. **Enforce strict guardrails**:
   - Extracted slots are stored in `call.context` and **always confirmed via `1 = confirm / 2 = say again`**.
   - Never pass `workers.safety_word` to the LLM.
   - Timeout = `5s`; on timeout or invalid JSON, fall back directly to the standard step-by-step `ivr.py` flow.
