"""Conversational AI Voice Agent (Groq openai/gpt-oss-120b + Sarvam TTS + PostgreSQL)."""
import json
import logging
import os
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.events import log_event
from app.models import Application, Call, ConsentLog, Employer, Job, Pincode, Worker
from app.services import nlu, sms

log = logging.getLogger(__name__)

VALID_CATEGORIES = sorted(nlu.VALID_CATEGORIES)

WELCOME_PROMPT = (
    "नमस्ते, काम लाइन में आपका स्वागत है। काम लाइन कभी भी आपसे पैसे, OTP, या बैंक विवरण की मांग नहीं करता है। "
    "कृपया अपना नाम और किस काम की तलाश है, बताइए।"
)


def welcome_prompt(lang: str) -> str:
    if lang == "en-IN":
        return (
            "Namaste, welcome to Kaam Line. Kaam Line never asks you for money, OTP, or bank details. "
            "Please tell me your name and what kind of work you are looking for."
        )
    return WELCOME_PROMPT


def _call_groq_json(messages: list[dict[str, str]]) -> dict[str, Any]:
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if not groq_key:
        return {}
    model = os.getenv("GROQ_LLM_MODEL", nlu.DEFAULT_GROQ_MODEL).strip() or nlu.DEFAULT_GROQ_MODEL
    resp = httpx.post(
        nlu.GROQ_CHAT_URL,
        headers={"Authorization": f"Bearer {groq_key}"},
        json={
            "model": model,
            "messages": messages,
            "temperature": 0.25,
            "max_tokens": 2048,
            "response_format": {"type": "json_object"},
        },
        timeout=15.0,
    )
    resp.raise_for_status()
    choices = resp.json().get("choices") or []
    if not choices:
        return {}
    raw = str(choices[0].get("message", {}).get("content", "")).strip()
    if raw.startswith("```"):
        raw = raw.strip("`").removeprefix("json").strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end > start:
            data = json.loads(raw[start : end + 1])
        else:
            raise
    return data if isinstance(data, dict) else {}


def _find_matching_job(db: Session, profile: dict[str, Any]) -> dict[str, Any] | None:
    """Search real published jobs in PostgreSQL matching the worker's profile."""
    cats = profile.get("categories") or []
    min_wage = int(profile.get("min_daily_wage") or 0)

    jobs = db.scalars(
        select(Job).where(Job.status == "published").order_by(Job.daily_wage.desc(), Job.id.asc())
    ).all()
    if not jobs:
        return None

    # Score jobs by category match and wage match; pick best published job.
    best = None
    best_score = -1
    for j in jobs:
        score = 0
        if cats and j.category in cats:
            score += 10
        if j.daily_wage >= min_wage:
            score += 5
        if score > best_score:
            best_score = score
            best = j

    if best is None:
        return None

    emp = db.get(Employer, best.employer_id)
    pin = db.get(Pincode, best.pincode)
    return {
        "id": best.id,
        "job_code": best.job_code,
        "title": best.title,
        "category": best.category,
        "description": best.description,
        "daily_wage": best.daily_wage,
        "pay_cycle": best.pay_cycle,
        "hours_per_day": float(best.hours_per_day),
        "days_per_week": best.days_per_week,
        "benefits": best.benefits or [],
        "business_name": emp.business_name if emp else "Employer",
        "village": pin.village if pin else best.pincode,
    }


def _apply_matched_job(db: Session, worker: Worker, job_info: dict[str, Any], lang: str) -> None:
    job_id = int(job_info["id"])
    db.add(ConsentLog(worker_id=worker.id, job_id=job_id, purpose="share_with_employer", channel="call"))
    existing = db.scalar(
        select(Application).where(Application.job_id == job_id, Application.worker_id == worker.id)
    )
    if existing is None:
        app_row = Application(job_id=job_id, worker_id=worker.id, status="applied", channel="call")
        db.add(app_row)
        db.flush()
        app_id = app_row.id
    else:
        app_id = existing.id

    sms.send_sms(
        db,
        worker.phone,
        "applied",
        lang,
        {"job_code": job_info["job_code"], "business": job_info["business_name"]},
        job_id=job_id,
        application_id=app_id,
    )
    log_event(db, "consent", "ai_call_apply", {"job_code": job_info["job_code"]}, job_id=job_id, worker_id=worker.id)


def _upsert_worker_from_profile(db: Session, phone: str, profile: dict[str, Any]) -> Worker:
    w = db.scalar(select(Worker).where(Worker.phone == phone))
    if w is None:
        w = Worker(phone=phone, status="registering")
        db.add(w)
        db.flush()

    if profile.get("language"):
        w.language = str(profile["language"])
    if profile.get("name"):
        w.name = str(profile["name"])
    if profile.get("address_text"):
        w.address_text = str(profile["address_text"])
    if profile.get("is_adult") is True:
        w.is_adult = True
    if profile.get("categories"):
        cats = [c for c in profile["categories"] if c in nlu.VALID_CATEGORIES]
        if cats:
            w.categories = cats
    if profile.get("max_km"):
        w.max_km = max(1, int(profile["max_km"]))
    if profile.get("min_daily_wage") is not None:
        w.min_daily_wage = max(0, int(profile["min_daily_wage"]))
    if profile.get("safety_word"):
        w.safety_word = str(profile["safety_word"])
        w.status = "active"
    db.flush()
    return w


def process_ai_turn(db: Session, call: Call, user_text: str) -> tuple[str, str, bool]:
    """Advance the conversational AI agent by one user turn.

    Returns `(reply_text, lang, ended)`.
    """
    ctx = dict(call.context or {})
    profile: dict[str, Any] = dict(ctx.get("profile") or {})
    history: list[dict[str, str]] = list(ctx.get("history") or [])
    matched_job: dict[str, Any] | None = ctx.get("matched_job")
    applied = bool(ctx.get("applied", False))
    lang = str(ctx.get("lang") or profile.get("language") or "hi-IN")

    # Search DB for a real job as soon as profile has categories (and hasn't matched yet).
    if matched_job is None and profile.get("categories") and profile.get("min_daily_wage") is not None:
        matched_job = _find_matching_job(db, profile)
        if matched_job:
            ctx["matched_job"] = matched_job

    system_prompt = f"""You are a professional, courteous Indian helpline executive for Kaam Line speaking with workers over a phone call.

## CORE PERSONA & DOMAIN LOCK (STRICT):
- Tone: Full Professional, respectful, and clear. Always address the caller as "आप" (Aap). Never use casual slang ("भाई", "यार", "सीन") or stiff textbook Sanskritized words.
- Strict Domain Lock: You ONLY help with Kaam Line tasks (worker registration, job matching, job details, applying, safety word, wage complaints, and scam protection).
- Off-Topic Refusal: If the caller asks ANYTHING unrelated to Kaam Line (general knowledge, weather, jokes, politics, coding, etc.), politely refuse in 1 sentence ("माफ कीजिए, मैं केवल काम लाइन पर नौकरी और आवेदन से जुड़ी सहायता कर सकता हूँ।") and ask for the next required registration/job detail.

## VOICE-FIRST CONSTRAINTS (STRICT):
1. Brevity: Keep every reply strictly 1 to 2 short sentences. Never output long paragraphs.
2. Turn-taking: Ask only ONE clear question or confirmation per turn.
3. Pure Speech: NEVER use bullet points, asterisks (*), markdown, or special symbols in "reply".

## TTS FORMATTING RULES:
- Write Hindi/regional words in native script (Devanagari हिंदी, বাংলা, தமிழ், etc.) and English loan/technical words in Latin script (e.g., "आपका job application confirm हो गया है"). NEVER write Romanized Hindi.

Current collected profile JSON: {json.dumps(profile, ensure_ascii=False)}
Matched job from database (ONLY state facts from this object, never invent jobs/wages): {json.dumps(matched_job, ensure_ascii=False)}
Already applied: {applied}

Your conversation flow:
1. Detect language automatically from the user's message (if they speak Hindi/Devanagari or Hinglish, set language="hi-IN" and continue in Hindi without asking language again).
2. Extract ALL fields the caller already gave into "updates" immediately without re-asking. Collect missing fields ONE question at a time:
   - name and address_text (area/village/city)
   - is_adult (must be 18+) and categories (choose from {VALID_CATEGORIES})
   - max_km (travel distance in km) and min_daily_wage (rupees/day)
3. Once categories & min_daily_wage are known, if matched_job is present, share the key details (title, business_name, village, daily_wage) and ask if they want to apply.
4. Answer questions about timing/pay/benefits using ONLY matched_job, and ask explicit consent to apply.
5. When user says yes/apply, set action="apply_job".
6. After applying, ask for a secret "safety_word" so they can verify future Kaam Line calls.
7. Once safety_word is provided, set action="finish_call" and say goodbye warmly ("Thank you जी, all the best!").

Return STRICT JSON with keys:
{{
  "reply": "pure conversational speech (1-2 short sentences, no markdown)",
  "language": "BCP-47 tag like hi-IN or en-IN",
  "updates": {{
    "name": "string or null",
    "address_text": "string or null",
    "is_adult": true/false/null,
    "categories": ["..."] or null,
    "max_km": integer or null,
    "min_daily_wage": integer or null,
    "safety_word": "string or null"
  }},
  "action": "none" | "search_jobs" | "apply_job" | "finish_call"
}}"""

    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history[-10:])
    messages.append({"role": "user", "content": user_text})

    try:
        out = _call_groq_json(messages)
    except Exception as exc:
        log.warning("Groq AI agent fallback: %s", exc)
        out = {}

    if not out or not out.get("reply"):
        return (
            "Maaf kijiye, network thoda slow hai. Kripya apna naam aur kaam dobara batayein.",
            lang,
            False,
        )

    updates = out.get("updates") or {}
    if isinstance(updates, dict):
        for k in ("name", "address_text", "is_adult", "categories", "max_km", "min_daily_wage", "safety_word"):
            val = updates.get(k)
            if val is not None and val != "" and val != []:
                profile[k] = val

    if out.get("language"):
        lang = str(out["language"])
        profile["language"] = lang

    worker = _upsert_worker_from_profile(db, call.phone, profile)

    # Search DB if LLM requested search_jobs or if categories+wage just became available
    action = str(out.get("action") or "none")
    if matched_job is None and (action == "search_jobs" or (profile.get("categories") and profile.get("min_daily_wage") is not None)):
        matched_job = _find_matching_job(db, profile)
        if matched_job:
            ctx["matched_job"] = matched_job
            # Let Groq immediately present the newly found job if its first reply didn't mention it yet.
            reply_low = str(out.get("reply", "")).lower()
            if matched_job["business_name"].lower() not in reply_low and matched_job["title"].lower() not in reply_low:
                follow_msg = (
                    f"[System: Match found in DB -> {json.dumps(matched_job, ensure_ascii=False)}. "
                    "Present this job to the worker now and ask if they want details on call or SMS.]"
                )
                try:
                    out2 = _call_groq_json(messages + [{"role": "user", "content": follow_msg}])
                    if out2.get("reply"):
                        out = out2
                except Exception:
                    pass

    if action == "apply_job" and matched_job and not applied:
        _apply_matched_job(db, worker, matched_job, lang)
        applied = True
        ctx["applied"] = True

    ended = False
    if action == "finish_call" or profile.get("safety_word"):
        worker.status = "active"
        db.add(ConsentLog(worker_id=worker.id, purpose="registration", channel="call"))
        sms.send_sms(db, worker.phone, "registered", lang, {"name": worker.name or "Friend"})
        log_event(db, "signup", "ai_worker_registered", {"phone": worker.phone}, worker_id=worker.id)
        ended = True

    reply = str(out.get("reply") or "").replace("*", "").replace("#", "").strip()
    history.append({"role": "user", "content": user_text})
    history.append({"role": "assistant", "content": reply})

    ctx["profile"] = profile
    ctx["history"] = history[-12:]
    ctx["lang"] = lang
    ctx["matched_job"] = matched_job
    ctx["applied"] = applied
    call.context = ctx
    db.flush()

    return reply, lang, ended
