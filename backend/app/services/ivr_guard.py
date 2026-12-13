"""Keeps the Classic IVR call on Kaam Line.

During any step where the caller speaks:
- a question about Kaam Line (jobs, wages, registration, safety) is answered briefly, then the step is repeated;
- anything else gets a fixed reply: 1st time "I can only talk about Kaam Line here" + the step again,
  2nd time a warning that one more will end the call, 3rd time the call ends.

A caller whose calls end that way is blocked when it keeps happening:
2nd such call -> blocked for 7 days, 3rd -> 30 days, 4th or more -> always.

All fixed sentences below never change, so their audio is generated once (sarvam.tts caches by text)
and replayed after that. Only real answers to Kaam Line questions are new speech.
Each call-ended-for-this event is an agent_events row (fraud_shield / call_ended_off_topic), so no new table.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.events import log_event
from app.models import AgentEvent, Call

log = logging.getLogger(__name__)

ACTION = "call_ended_off_topic"
BLOCK_FOR = {2: timedelta(days=7), 3: timedelta(days=30)}   # 4 or more: always

TEXT = {
    "redirect": {
        "hi-IN": "मैं यहाँ सिर्फ़ काम लाइन से जुड़ी बातें बता सकती हूँ।",
        "en-IN": "I can only help with Kaam Line here.",
    },
    "warn": {
        "hi-IN": "आपने काम लाइन से जुड़ी बात नहीं पूछी है। अगर आप एक बार और ऐसा करेंगे, तो आपकी कॉल समाप्त हो जाएगी।",
        "en-IN": "You did not ask about Kaam Line. If you do this once more, your call will end.",
    },
    "end": {
        "hi-IN": "काम लाइन से जुड़ी बात न होने के कारण यह कॉल समाप्त की जा रही है। धन्यवाद।",
        "en-IN": "This call is ending because it was not about Kaam Line. Thank you.",
    },
    "blocked_for_now": {
        "hi-IN": "पिछली कॉलों में काम लाइन से अलग बातें पूछी गईं, इसलिए आपका नंबर कुछ दिनों के लिए रोका गया है। बाद में कॉल करें।",
        "en-IN": "Your number is paused for some days because earlier calls were not about Kaam Line. Please call later.",
    },
    "blocked_always": {
        "hi-IN": "पिछली कॉलों में बार-बार काम लाइन से अलग बातें पूछी गईं, इसलिए आपका नंबर काम लाइन पर रोक दिया गया है।",
        "en-IN": "Your number is blocked on Kaam Line because earlier calls were repeatedly not about Kaam Line.",
    },
}

# Words that make a spoken reply look like a question rather than an answer to the step.
_QUESTION_WORDS = {
    "kya", "kaise", "kaisa", "kaisi", "kyun", "kyon", "kab", "kahan", "kaun", "kitna", "kitne", "batao", "bataiye",
    "batayiye", "what", "how", "why", "when", "where", "who", "which", "tell", "क्या", "कैसे", "कैसा", "कैसी", "क्यों",
    "कब", "कहाँ", "कहां", "कौन", "कितना", "कितने", "बताओ", "बताइए", "बताइये",
}
# Words that make a question clearly about Kaam Line (used when no AI is available).
_ON_TOPIC = {
    "free", "muft", "fees", "fee", "pay", "paid", "money", "cost", "charge", "फ्री", "मुफ़्त", "मुफ्त", "फ़ीस",
    "kaam", "job", "naukri", "majdoori", "mazdoori", "wage", "paisa", "paise", "salary", "tankhwah", "registration",
    "register", "pin", "pincode", "sms", "scam", "fraud", "employer", "malik", "kaamline", "line", "apply", "aavedan",
    "free", "muft", "fees", "fee", "काम", "नौकरी", "फ्री", "मुफ़्त", "मुफ्त", "फ़ीस", "मज़दूरी", "मजदूरी", "पैसा", "पैसे", "तनख़्वाह", "तनखा", "रजिस्ट्रेशन", "पिन", "मालिक", "आवेदन", "धोखा",
}


def text(key: str, lang: str) -> str:
    v = TEXT[key]
    return v.get(lang) or v["hi-IN"]


def looks_like_question(spoken: str) -> bool:
    low = spoken.lower()
    words = set(re.findall(r"[\wऀ-ॿ]+", low))
    return "?" in low or bool(words & _QUESTION_WORDS)


def judge(spoken: str, lang: str, step: str) -> tuple[str, str | None]:
    """('answer', reply) for a Kaam Line question, ('off_topic', None) for anything else,
    ('step', None) when the caller is simply answering the step."""
    if not looks_like_question(spoken):
        return "step", None
    try:
        from app.services import nlu
        raw = nlu._llm_generate(
            "You classify one utterance from a caller on Kaam Line, a free job helpline for rural workers "
            "(jobs near them, wages, registration, job alerts by SMS, scam safety, complaints about employers). "
            f"The call is at step '{step}'. Utterance: {spoken!r}. "
            'Return JSON only: {"kind": "step" | "kaam_line_question" | "off_topic", "reply": "..."}. '
            '"step": the caller is answering the step. "kaam_line_question": a question about Kaam Line or its jobs; '
            f"then reply in {lang}, 1-2 short spoken sentences, respectful, never ask for money. "
            '"off_topic": anything else (cricket, films, weather, jokes, other services); reply "".',
            json_mode=True, timeout=4.5)
        try:
            data = json.loads(raw)
        except (TypeError, ValueError):            # the model answered in plain words: use them as the answer
            return ("answer", raw.strip()) if raw and raw.strip() else ("step", None)
        kind = data.get("kind")
        if kind == "kaam_line_question":
            return "answer", (data.get("reply") or "").strip() or None
        if kind == "off_topic":
            return "off_topic", None
        return "step", None
    except Exception:                                     # classifier not reachable: a simple word check,
        words = set(re.findall(r"[\wऀ-ॿ]+", spoken.lower()))   # then the IVR's own answer function
        if not words & _ON_TOPIC:
            return "off_topic", None
        from app.services import nlu
        return "answer", nlu.answer_worker_question(spoken, lang, step)


def strike(db: Session, call: Call, ctx: dict) -> str:
    """Count an off-topic question on this call. Returns 'redirect', 'warn' or 'end'."""
    n = int(ctx.get("off_topic", 0)) + 1
    ctx["off_topic"] = n
    call.context = ctx
    if n >= 3:
        log_event(db, "fraud_shield", ACTION, {"phone": call.phone, "call_id": call.id})
        return "end"
    return "warn" if n == 2 else "redirect"


def blocked(db: Session, phone: str, now: datetime | None = None) -> str | None:
    """None if the phone may call; 'blocked_for_now' or 'blocked_always' otherwise."""
    rows = db.scalars(select(AgentEvent.created_at).where(
        AgentEvent.agent == "fraud_shield", AgentEvent.action == ACTION,
        AgentEvent.detail["phone"].astext == phone).order_by(AgentEvent.created_at)).all()
    n = len(rows)
    if n >= 4:
        return "blocked_always"
    if n in BLOCK_FOR and (now or datetime.now(timezone.utc)) < rows[-1] + BLOCK_FOR[n]:
        return "blocked_for_now"
    return None
