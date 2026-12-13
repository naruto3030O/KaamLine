"""Government schemes by SMS, with a follow-up call when the worker does not answer.

The list (backend/data/schemes.json) is curated by hand from official sites: myScheme.gov.in has no open API.
A worker gets the scheme that fits their type of work first (PM Vishwakarma for masons and tailors, MGNREGA for
farm work...), then the ones for every young worker (skill training), then the ones for everyone (e-Shram,
pension, accident insurance). Each scheme is sent to a worker at most once.

If the worker sends no SMS back within `delay_seconds` (an hour in real use, seconds in the demo),
trigger_scheme_calls places a call that reads the scheme out; 1 repeats it, anything else ends the call.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.events import log_event
from app.models import AgentEvent, Call, Message, Worker
from app.services import sms

DATA = Path(__file__).resolve().parents[2] / "data" / "schemes.json"
SENT = "scheme_sent"


@lru_cache(maxsize=1)
def all_schemes() -> list[dict]:
    return json.loads(DATA.read_text(encoding="utf-8"))["schemes"]


def _l(field: dict, lang: str) -> str:
    return field.get(lang) or field.get("hi-IN") or field["en-IN"]


def _sent_ids(db: Session, phone: str) -> set[str]:
    rows = db.scalars(select(AgentEvent.detail).where(AgentEvent.agent == "matching", AgentEvent.action == SENT,
                                                      AgentEvent.detail["phone"].astext == phone)).all()
    return {r.get("scheme") for r in rows}


def for_worker(db: Session, worker: Worker) -> list[dict]:
    """Schemes for this worker, best fit first, leaving out ones already sent."""
    cats = set(worker.categories or [])
    done = _sent_ids(db, worker.phone)

    def rank(s: dict) -> int:
        if set(s["for"]) & cats:
            return 0                       # made for their type of work
        if s.get("youth"):
            return 1                       # training and first jobs for young workers
        return 2                           # for every worker
    fitting = [s for s in all_schemes() if "*" in s["for"] or set(s["for"]) & cats]
    return sorted((s for s in fitting if s["id"] not in done), key=rank)


def send_scheme_sms(db: Session, worker: Worker) -> dict | None:
    """Send the best-fitting scheme this worker has not had yet. Returns the scheme, or None if none is left."""
    options = for_worker(db, worker)
    if not options:
        return None
    s, lang = options[0], worker.language or "hi-IN"
    message_id = sms.send_sms(db, worker.phone, "scheme_info", lang,
                              {"scheme": _l(s["name"], lang), "summary": _l(s["summary"], lang), "where": _l(s["where"], lang)})
    log_event(db, "matching", SENT, {"phone": worker.phone, "scheme": s["id"], "message_id": message_id}, worker_id=worker.id)
    return s


def call_text(scheme: dict, lang: str, name: str) -> str:
    if lang == "en-IN":
        return (f"Namaste {name}, this is Kaam Line. We sent you an SMS about a government scheme: {_l(scheme['name'], lang)}. "
                f"{_l(scheme['summary'], lang)} To apply: {_l(scheme['where'], lang)}. It is free; never pay anyone for it. "
                "Press 1 to hear this again, or 2 to end the call.")
    return (f"नमस्ते {name} जी, काम लाइन से बोल रहे हैं। हमने आपको एक सरकारी योजना का SMS भेजा था: {_l(scheme['name'], 'hi-IN')}। "
            f"{_l(scheme['summary'], 'hi-IN')} आवेदन के लिए: {_l(scheme['where'], 'hi-IN')}। यह मुफ़्त है, इसके लिए किसी को पैसे न दें। "
            "दोबारा सुनने के लिए 1 दबाएँ, कॉल खत्म करने के लिए 2 दबाएँ।")


def trigger_scheme_calls(db: Session, delay_seconds: int = 3600, phone: str | None = None) -> int:
    """Call workers who got a scheme SMS at least `delay_seconds` ago and sent nothing back since."""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=max(0, delay_seconds))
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
        replied = db.scalar(select(Message.id).where(Message.phone == msg.phone, Message.direction == "in",
                                                     Message.created_at >= msg.created_at))
        already = db.scalar(select(Call.id).where(Call.phone == msg.phone, Call.step == "scheme_call",
                                                  Call.context["message_id"].astext == str(msg.id)))
        if replied or already:
            continue
        sent = db.scalars(select(AgentEvent).where(AgentEvent.agent == "matching", AgentEvent.action == SENT,
                                                   AgentEvent.detail["message_id"].astext == str(msg.id))).first()
        scheme = next((s for s in all_schemes() if sent and s["id"] == sent.detail.get("scheme")), None)
        if scheme is None:
            continue
        lang = worker.language or "hi-IN"
        name = worker.name or ("दोस्त" if lang != "en-IN" else "friend")
        db.add(Call(phone=worker.phone, direction="out", purpose="followup", status="ringing", step="scheme_call",
                    context={"lang": lang, "message_id": msg.id, "scheme": scheme["id"], "prompt": call_text(scheme, lang, name)}))
        log_event(db, "followup", "scheme_call_placed", {"phone": worker.phone, "scheme": scheme["id"]}, worker_id=worker.id)
        placed += 1
    db.flush()
    return placed


def call_step(call: Call, tts, clean, *, ended: bool = False, prompt: str | None = None) -> dict:
    """The step the phone shows and speaks. `tts` and `clean` are the IVR's own speech helpers."""
    ctx = call.context or {}
    lang = ctx.get("lang", "hi-IN")
    text = prompt or ctx.get("prompt", "")
    return {"call_id": call.id, "step": "scheme_call", "language": lang, "prompt_text": text,
            "audio_url": tts(clean(text, lang), lang), "expect": "none" if ended else "dtmf",
            "max_digits": 0 if ended else 1, "max_seconds": 0, "transcript": None, "ended": ended}


def handle_call_input(db: Session, call: Call, digit: str, tts, clean) -> dict:
    if digit == "1":
        return call_step(call, tts, clean)
    lang = (call.context or {}).get("lang", "hi-IN")
    call.status, call.ended_at = "completed", datetime.now(timezone.utc)
    bye = "Thank you. Kaam Line never asks for money." if lang == "en-IN" else "धन्यवाद। काम लाइन कभी पैसे नहीं मांगती।"
    return call_step(call, tts, clean, ended=True, prompt=bye)
