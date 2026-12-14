"""Government schemes by SMS, IVR menu (option 7), AI agent, and reminder calls.

The list (backend/data/schemes.json) is curated from official portals (myScheme.gov.in has no open API).
Workers get schemes matching their state (via PIN code), work type, and youth/education profile,
plus non-obvious eligibility conditions highlighted without nagging about universal docs like Aadhaar.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.events import log_event
from app.models import AgentEvent, Call, Message, Pincode, Worker
from app.services import nlu, sms

DATA = Path(__file__).resolve().parents[2] / "data" / "schemes.json"
SENT = "scheme_sent"

_STATE_ALIASES = {
    "up": "Uttar Pradesh",
    "uttar pradesh": "Uttar Pradesh",
    "bihar": "Bihar",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "maharashtra": "Maharashtra",
    "madhya pradesh": "Madhya Pradesh",
    "mp": "Madhya Pradesh",
    "rajasthan": "Rajasthan",
    "karnataka": "Karnataka",
    "tamil nadu": "Tamil Nadu",
}


@lru_cache(maxsize=1)
def all_schemes() -> list[dict]:
    return json.loads(DATA.read_text(encoding="utf-8"))["schemes"]


def _l(field: dict, lang: str, *, translate: bool = False) -> str:
    if not isinstance(field, dict):
        return str(field or "")
    if field.get(lang):
        return str(field[lang])
    base = str(field.get("hi-IN") or field.get("en-IN") or next(iter(field.values()), ""))
    if translate and base and lang not in ("hi-IN", "en-IN"):
        src = "hi-IN" if field.get("hi-IN") else "en-IN"
        return nlu.translate_with_llm(base, src, lang)
    return base


def _worker_state(db: Session, worker: Worker) -> str | None:
    if worker.pincode:
        pin = db.get(Pincode, worker.pincode)
        if pin and pin.state:
            return pin.state.strip()
    addr = (worker.address_text or "").lower()
    for key, canonical in _STATE_ALIASES.items():
        if key in addr:
            return canonical
    return None


def _state_matches(scheme: dict, worker_state: str | None) -> bool:
    states = scheme.get("state") or ["ALL"]
    if isinstance(states, str):
        states = [states]
    norm = {str(s).strip().lower() for s in states if s}
    if "all" in norm:
        return True
    if not worker_state:
        return False
    return worker_state.strip().lower() in norm


def _sent_ids(db: Session, worker: Worker) -> set[str]:
    deleted_at = db.scalar(
        select(AgentEvent.created_at)
        .where(AgentEvent.worker_id == worker.id, AgentEvent.action == "worker_deleted_data")
        .order_by(AgentEvent.id.desc())
        .limit(1)
    )
    q = select(AgentEvent.detail, AgentEvent.created_at).where(
        AgentEvent.agent == "matching",
        AgentEvent.action == SENT,
        (AgentEvent.worker_id == worker.id) | (AgentEvent.detail["phone"].astext == worker.phone),
    )
    out: set[str] = set()
    for detail, created_at in db.execute(q).all():
        if deleted_at and created_at and created_at <= deleted_at:
            continue
        if isinstance(detail, dict) and detail.get("scheme"):
            out.add(str(detail["scheme"]))
    return out


def _is_state_specific(scheme: dict, worker_state: str | None) -> bool:
    if not worker_state:
        return False
    states = scheme.get("state") or ["ALL"]
    if isinstance(states, str):
        states = [states]
    norm = {str(s).strip().lower() for s in states if s}
    return "all" not in norm and worker_state.strip().lower() in norm


def for_worker(db: Session, worker: Worker, *, include_sent: bool = False) -> list[dict]:
    """Schemes for this worker (by state and work type), best fit first (state-specific prioritised when matched)."""
    cats = set(worker.categories or [])
    worker_state = _worker_state(db, worker)
    done = set() if include_sent else _sent_ids(db, worker)

    def sort_key(s: dict) -> tuple[int, int]:
        if set(s["for"]) & cats:
            tier = 0                       # made for their type of work
        elif s.get("youth"):
            tier = 1                       # training and first jobs for young workers
        else:
            tier = 2                       # for every worker
        state_prio = 0 if _is_state_specific(s, worker_state) else 1
        return (tier, state_prio)

    fitting = [
        s
        for s in all_schemes()
        if _state_matches(s, worker_state) and ("*" in s["for"] or set(s["for"]) & cats)
    ]
    return sorted((s for s in fitting if s["id"] not in done), key=sort_key)


_CONDITION_LABEL = {
    "hi-IN": "शर्त",
    "en-IN": "Condition",
    "mr-IN": "अट",
    "bn-IN": "শর্ত",
    "ta-IN": "நிபந்தனை",
    "te-IN": "షరతు",
    "kn-IN": "ಷರತ್ತು",
    "ml-IN": "നിബന്ധന",
    "gu-IN": "શરત",
    "pa-IN": "ਸ਼ਰਤ",
    "od-IN": "ସର୍ତ୍ତ",
}


def condition_prefix(lang: str, cond_txt: str) -> str:
    txt = (cond_txt or "").strip()
    if not txt:
        return ""
    label = _CONDITION_LABEL.get(lang, "Condition")
    return f" {label}: {txt}"


def _format_eligibility_note(scheme: dict, lang: str, *, translate: bool = False) -> str:
    elig_text = _l(scheme.get("eligibility") or {}, lang, translate=translate).strip()
    return condition_prefix(lang, elig_text)


def send_scheme_sms(db: Session, worker: Worker) -> dict | None:
    """Send the best-fitting scheme this worker has not had yet. Returns the scheme, or None if none is left."""
    options = for_worker(db, worker)
    if not options:
        return None
    s, lang = options[0], worker.language or "hi-IN"
    elig_note = _format_eligibility_note(s, lang)
    message_id = sms.send_sms(
        db,
        worker.phone,
        "scheme_info",
        lang,
        {
            "scheme": _l(s["name"], lang),
            "summary": _l(s["summary"], lang),
            "eligibility_note": elig_note,
            "where": _l(s["where"], lang),
        },
    )
    log_event(
        db,
        "matching",
        SENT,
        {"scheme": s["id"], "message_id": message_id},
        worker_id=worker.id,
    )
    return s


def evaluated_for_worker(db: Session, worker: Worker, lang: str, *, limit: int = 5) -> list[dict]:
    """Return schemes ranked & enriched by model eligibility evaluation (unknown special conditions only)."""
    candidates = for_worker(db, worker, include_sent=True)
    if not candidates:
        return []
    profile = {
        "categories": worker.categories or [],
        "state": _worker_state(db, worker) or "",
        "address_text": worker.address_text or "",
        "is_adult": worker.is_adult,
    }
    return nlu.evaluate_schemes_for_worker(candidates[:limit], profile, lang)


def _short_phrase(text: str, max_len: int = 115) -> str:
    """Keep one complete spoken clause without cutting mid-number or mid-sentence."""
    clean = " ".join((text or "").split()).strip()
    for sep in ("।", ". ", ";"):
        if sep in clean:
            first = clean.split(sep, 1)[0].strip()
            if len(first) >= 12 and len(first) <= max_len:
                return first
    if len(clean) <= max_len:
        return clean
    if "; " in clean:
        first = clean.split("; ", 1)[0].strip()
        if len(first) <= max_len:
            return first
    return clean[: max_len - 1].rsplit(" ", 1)[0].rstrip(",;:")


def send_scheme_detail_sms(db: Session, worker: Worker, scheme_item: dict, lang: str) -> int:
    """Send full scheme info (summary, condition, Cyber Cafe/CSC portal) via SMS."""
    if "scheme" in scheme_item and "where" in scheme_item and isinstance(scheme_item.get("scheme"), str):
        title = scheme_item["scheme"]
        summary = scheme_item.get("summary", "")
        elig_note = scheme_item.get("eligibility_note", "")
        where = scheme_item.get("where", "")
    else:
        title = _l(scheme_item.get("name") or {}, lang)
        summary = _l(scheme_item.get("summary") or {}, lang)
        cond_txt = str(scheme_item.get("condition_note") or "").strip() or _l(scheme_item.get("eligibility") or {}, lang).strip()
        elig_note = condition_prefix(lang, cond_txt)
        where = _l(scheme_item.get("where") or {}, lang)

    msg_id = sms.send_sms(
        db,
        worker.phone,
        "scheme_info",
        lang,
        {
            "scheme": title,
            "summary": summary,
            "eligibility_note": elig_note,
            "where": where,
        },
    )
    log_event(
        db,
        "matching",
        SENT,
        {"scheme": scheme_item.get("id"), "message_id": msg_id},
        worker_id=worker.id,
    )
    return msg_id


def voice_description(scheme: dict, lang: str) -> str:
    """Short spoken summary of a scheme: name + 2-3 key points only (full details go by SMS)."""
    ai_pitch = str(scheme.get("ai_pitch") or "").strip()
    if ai_pitch:
        return ai_pitch
    name = _l(scheme.get("name") or {}, lang)
    summary = _short_phrase(_l(scheme.get("summary") or {}, lang), 120)
    raw_cond = str(scheme.get("condition_note") or "").strip() or _l(scheme.get("eligibility") or {}, lang).strip()
    cond = _short_phrase(raw_cond, 95) if raw_cond else ""
    if lang == "hi-IN":
        cond_part = f" शर्त: {cond}।" if cond else ""
        return f"{name}: {summary}।{cond_part}"
    if lang == "en-IN":
        cond_part = f" Condition: {cond}." if cond else ""
        return f"{name}: {summary}.{cond_part}"
    label = _CONDITION_LABEL.get(lang, "Condition")
    cond_part = f" {label}: {cond}." if cond else ""
    return f"{name}: {summary}.{cond_part}"


def call_text(scheme: dict, lang: str, name: str) -> str:
    summary = _short_phrase(_l(scheme["summary"], lang), 90)
    if lang == "en-IN":
        return (
            f"Namaste {name}, this is Kaam Line. Scheme for you: {_l(scheme['name'], lang)} — {summary}. "
            "Full details and apply steps are in your SMS. Press 1 to repeat, or 2 to end."
        )
    return (
        f"नमस्ते {name} जी, काम लाइन से बोल रहे हैं। आपके लिए योजना है: {_l(scheme['name'], 'hi-IN')} — {summary}। "
        "पूरी जानकारी आपके SMS में भेजी गई है। दोबारा सुनने के लिए 1 दबाएँ, कॉल खत्म करने के लिए 2 दबाएँ।"
    )


def trigger_scheme_calls(db: Session, delay_seconds: int = 3600, phone: str | None = None) -> int:
    """Call workers who got a scheme SMS at least `delay_seconds` ago and sent nothing back since."""
    now = datetime.now(timezone.utc)
    cutoff = (now + timedelta(seconds=5)) if delay_seconds == 0 else (now - timedelta(seconds=delay_seconds))
    q = select(Message).where(Message.direction == "out", Message.template == "scheme_info", Message.created_at <= cutoff)
    if phone:
        q = q.where(Message.phone == phone)
    placed, seen = 0, set()
    for msg in db.scalars(q.order_by(Message.created_at.desc()).limit(20)):
        if msg.phone in seen:
            continue
        seen.add(msg.phone)
        worker = db.scalar(select(Worker).where(Worker.phone == msg.phone, Worker.status == "active"))
        if worker is None:
            continue
        replied = db.scalar(
            select(Message.id).where(
                Message.phone == msg.phone,
                Message.direction == "in",
                Message.created_at >= msg.created_at,
            )
        )
        already = db.scalar(
            select(Call.id).where(
                Call.phone == msg.phone,
                Call.step == "scheme_call",
                Call.context["message_id"].astext == str(msg.id),
            )
        )
        if replied or already:
            continue
        sent = db.scalars(
            select(AgentEvent).where(
                AgentEvent.agent == "matching",
                AgentEvent.action == SENT,
                AgentEvent.detail["message_id"].astext == str(msg.id),
            )
        ).first()
        scheme = next((s for s in all_schemes() if sent and s["id"] == sent.detail.get("scheme")), None)
        if scheme is None:
            continue
        lang = worker.language or "hi-IN"
        name = worker.name or ("दोस्त" if lang != "en-IN" else "friend")
        db.add(
            Call(
                phone=worker.phone,
                direction="out",
                purpose="followup",
                status="ringing",
                step="scheme_call",
                context={"lang": lang, "message_id": msg.id, "scheme": scheme["id"], "prompt": call_text(scheme, lang, name)},
            )
        )
        log_event(db, "followup", "scheme_call_placed", {"scheme": scheme["id"]}, worker_id=worker.id)
        placed += 1
    db.flush()
    return placed


def call_step(call: Call, tts, clean, *, ended: bool = False, prompt: str | None = None) -> dict:
    """The step the phone shows and speaks. `tts` and `clean` are the IVR's own speech helpers."""
    ctx = call.context or {}
    lang = ctx.get("lang", "hi-IN")
    text = prompt or ctx.get("prompt", "")
    return {
        "call_id": call.id,
        "step": "scheme_call",
        "language": lang,
        "prompt_text": text,
        "audio_url": tts(clean(text, lang), lang),
        "expect": "none" if ended else "dtmf",
        "max_digits": 0 if ended else 1,
        "max_seconds": 0,
        "transcript": None,
        "ended": ended,
    }


def handle_call_input(db: Session, call: Call, digit: str, tts, clean) -> dict:
    if digit == "1":
        return call_step(call, tts, clean)
    lang = (call.context or {}).get("lang", "hi-IN")
    call.status, call.ended_at = "completed", datetime.now(timezone.utc)
    bye = "Thank you. Kaam Line never asks for money." if lang == "en-IN" else "धन्यवाद। काम लाइन कभी पैसे नहीं मांगती।"
    return call_step(call, tts, clean, ended=True, prompt=bye)
