from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.auth import ApiError, require_sim_key
from app.core.config import settings
from app.core.db import get_db
from app.models import Call, Message, Worker
from app.services import followup, ivr, nlu, sarvam, schemes, shield, supabase_sync
from app.services.sms import handle_inbound_sms

router = APIRouter(
    prefix="/api/phone",
    tags=["phone"],
    dependencies=[Depends(require_sim_key)],
)


class InboundSmsRequest(BaseModel):
    body: str = Field(min_length=1, max_length=500)


class CreateCallRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    from_phone: str = Field(alias="from", min_length=4, max_length=20)
    to_number: str = Field(alias="to", min_length=3, max_length=20)
    mode: str | None = None


class ScamDemoRequest(BaseModel):
    phone: str = Field(min_length=4, max_length=20)
    type: str = Field(pattern="^(sms|call)$")


def _serialize_message(m: Message) -> dict:
    return {
        "id": m.id,
        "direction": m.direction,
        "sender": m.sender,
        "body": m.body,
        "template": m.template,
        "language": m.language,
        "read_at": m.read_at.isoformat() if m.read_at else None,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


@router.get("/{phone}/state")
def get_phone_state(phone: str, db: Session = Depends(get_db)):
    if supabase_sync.sync_messages_for_phone(db, phone) > 0:
        db.commit()
    ringing = db.scalar(
        select(Call)
        .where(Call.phone == phone, Call.status == "ringing")
        .order_by(Call.created_at.desc(), Call.id.desc())
        .limit(1)
    )
    unread_count = db.scalar(
        select(func.count())
        .select_from(Message)
        .where(Message.phone == phone, Message.direction == "out", Message.read_at.is_(None))
    ) or 0
    worker = db.scalar(
        select(Worker).where(Worker.phone == phone, Worker.status != "deleted")
    )
    return {
        "ringing_call": (
            {"id": ringing.id, "purpose": ringing.purpose, "direction": ringing.direction}
            if ringing
            else None
        ),
        "unread_count": int(unread_count),
        "registered": worker is not None,
    }


@router.get("/{phone}/messages")
def list_messages(phone: str, db: Session = Depends(get_db)):
    supabase_sync.sync_messages_for_phone(db, phone, force=True)
    now = datetime.now(timezone.utc)
    db.execute(
        update(Message)
        .where(Message.phone == phone, Message.direction == "out", Message.read_at.is_(None))
        .values(read_at=now)
    )
    db.commit()

    rows = db.scalars(
        select(Message)
        .where(Message.phone == phone)
        .order_by(Message.created_at.asc(), Message.id.asc())
    ).all()
    return [_serialize_message(m) for m in rows]


@router.post("/{phone}/messages")
def post_message(phone: str, payload: InboundSmsRequest, db: Session = Depends(get_db)):
    text = payload.body.strip()
    if not text:
        raise ApiError("EMPTY_MESSAGE", "Message body cannot be empty", 400)

    inbound, reply = handle_inbound_sms(db, phone, text)
    db.commit()
    db.refresh(inbound)
    if reply is not None:
        db.refresh(reply)

    return {
        "message": _serialize_message(inbound),
        "reply": _serialize_message(reply) if reply else None,
    }


def _get_call_or_404(db: Session, call_id: int) -> Call:
    call = db.get(Call, call_id)
    if call is None:
        raise ApiError("CALL_NOT_FOUND", f"Call {call_id} not found", 404)
    return call


@router.post("/calls")
def create_call(payload: CreateCallRequest, db: Session = Depends(get_db)):
    call, behaviour = ivr.start_call(
        db,
        payload.from_phone.strip(),
        payload.to_number.strip(),
        mode=payload.mode,
    )
    db.commit()
    return {
        "call_id": call.id if call else None,
        "behaviour": behaviour,
    }


@router.post("/calls/{call_id}/answer")
def answer_call(call_id: int, db: Session = Depends(get_db)):
    call = _get_call_or_404(db, call_id)
    step = ivr.answer_call(db, call)
    ivr.remember_prompt(call, step)
    db.commit()
    return step


@router.post("/calls/{call_id}/input")
async def call_input(
    call_id: int,
    digit: str | None = Form(default=None),
    text: str | None = Form(default=None),
    audio: UploadFile | None = File(default=None),
    silence: bool = Form(default=False),
    db: Session = Depends(get_db),
):
    call = _get_call_or_404(db, call_id)
    spoken = (text or "").strip() or None
    if audio is not None:
        audio_bytes = await audio.read()
        if audio_bytes:
            lang = (call.context or {}).get("lang", "hi-IN")
            stt_text = sarvam.stt(
                audio_bytes,
                lang=lang,
                filename=audio.filename or "speech.webm",
                content_type=audio.content_type or "audio/webm",
            )
            if stt_text:
                spoken = stt_text
    step = ivr.handle_input(db, call, digit=digit, text=spoken, silence=silence)
    db.commit()
    return step


@router.get("/audio/{cache_key}")
def get_cached_audio(cache_key: str):
    path = sarvam.get_cached_audio_path(cache_key)
    if path is None:
        raise ApiError("AUDIO_NOT_FOUND", "Cached audio not found", 404)
    return FileResponse(path, media_type="audio/wav")


class TtsStreamRequest(BaseModel):
    text: str = Field(min_length=1, max_length=3500)
    language: str = Field(default="hi-IN")


@router.post("/tts/stream")
def stream_tts(payload: TtsStreamRequest):
    return StreamingResponse(
        sarvam.stream_tts_chunks(payload.text, payload.language),
        media_type="audio/mpeg",
    )


@router.post("/calls/{call_id}/hangup")
def hangup_call(call_id: int, db: Session = Depends(get_db)):
    call = _get_call_or_404(db, call_id)
    status = ivr.hangup_call(db, call)
    db.commit()
    return {"status": status}


@router.post("/demo/run-followups")
def demo_run_followups(db: Session = Depends(get_db)):
    if not settings.DEMO_MODE:
        raise ApiError("DEMO_DISABLED", "Demo endpoints are disabled", 403)
    triggered = followup.run_due_followups(db, force_all=True)
    db.commit()
    return {"triggered": triggered}


class ReminderDemoRequest(BaseModel):
    phone: str | None = None
    delay_seconds: int = Field(default=3600, ge=0, le=86400)


@router.post("/demo/run-reminders")
def demo_run_reminders(payload: ReminderDemoRequest | None = None, db: Session = Depends(get_db)):
    if not settings.DEMO_MODE:
        raise ApiError("DEMO_DISABLED", "Demo endpoints are disabled", 403)
    req = payload or ReminderDemoRequest()
    triggered = ivr.trigger_job_reminders(
        db,
        delay_seconds=req.delay_seconds,
        phone=req.phone.strip() if req.phone else None,
    )
    # Added by A: unanswered government-scheme SMS get a call too.
    triggered += schemes.trigger_scheme_calls(db, req.delay_seconds, req.phone.strip() if req.phone else None)
    db.commit()
    return {"triggered": triggered}


class SchemeDemoRequest(BaseModel):
    phone: str


@router.post("/demo/send-scheme")
def demo_send_scheme(payload: SchemeDemoRequest, db: Session = Depends(get_db)):
    """Added by A: send the next government scheme that fits this worker (demo button on the phone simulator)."""
    if not settings.DEMO_MODE:
        raise ApiError("DEMO_DISABLED", "Demo endpoints are disabled", 403)
    worker = db.scalar(select(Worker).where(Worker.phone == payload.phone.strip(), Worker.status == "active"))
    if worker is None:
        raise ApiError("WORKER_NOT_FOUND", "Register this number first: schemes are chosen by the work they do.", 404)
    scheme = schemes.send_scheme_sms(db, worker)
    db.commit()
    return {"sent": scheme is not None, "scheme": scheme["id"] if scheme else None}


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    source_lang: str = Field(default="hi-IN")


@router.post("/translate")
def translate_text(payload: TranslateRequest):
    if payload.source_lang.startswith("en") or payload.text.isascii():
        return {"english": payload.text}
    return {"english": nlu.translate_with_llm(payload.text, payload.source_lang, "en-IN")}


@router.post("/demo/scam")
def demo_scam(payload: ScamDemoRequest, db: Session = Depends(get_db)):
    if not settings.DEMO_MODE:
        raise ApiError("DEMO_DISABLED", "Demo endpoints are disabled", 403)
    res = shield.create_scam_demo(db, payload.phone.strip(), payload.type)
    db.commit()
    return res
