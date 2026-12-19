"""Scam shield: fraud reporting, 2-worker warning broadcast, and scam demo."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.events import log_event
from app.models import Call, FraudReport, JobAlert, Message, Worker
from app.services import sms

SCAM_DEMO_NUMBER = "+919999888777"


def normalize_phone(raw: str) -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) >= 10:
        return f"+91{digits[-10:]}"
    return raw.strip()


def report_fraud(db: Session, worker_id: int, suspect_number: str, note: str | None = None) -> dict:
    """Record a fraud report; if 2+ distinct workers report the same number, broadcast fraud_warning."""
    suspect = normalize_phone(suspect_number)
    if not suspect:
        return {"reported": False, "reporters": 0, "warnings_sent": 0}

    existing = db.scalar(
        select(FraudReport).where(
            FraudReport.worker_id == worker_id,
            FraudReport.suspect_number == suspect,
        )
    )
    if existing is None:
        db.add(FraudReport(worker_id=worker_id, suspect_number=suspect, note=note))
        db.flush()

    log_event(
        db,
        "fraud_shield",
        "fraud_reported",
        {"suspect_last4": suspect[-4:], "note": note},
        worker_id=worker_id,
    )

    reporters = db.scalar(
        select(func.count(func.distinct(FraudReport.worker_id))).where(
            FraudReport.suspect_number == suspect
        )
    ) or 0

    warnings_sent = 0
    if reporters >= 2:
        cutoff = datetime.now(timezone.utc) - timedelta(days=30)
        alerted_workers = db.scalars(
            select(Worker)
            .join(JobAlert, JobAlert.worker_id == Worker.id)
            .where(JobAlert.sent_at >= cutoff, Worker.status != "deleted")
            .distinct()
        ).all()

        last4 = suspect[-4:]
        for w in alerted_workers:
            already_warned = db.scalar(
                select(Message).where(
                    Message.phone == w.phone,
                    Message.template == "fraud_warning",
                    Message.body.contains(last4),
                ).limit(1)
            )
            if already_warned is None:
                sms.send_sms(db, w.phone, "fraud_warning", w.language, {"suspect_number": last4})
                warnings_sent += 1

        log_event(
            db,
            "fraud_shield",
            "fraud_warning_broadcast",
            {"suspect_last4": last4, "reporters": int(reporters), "warnings_sent": warnings_sent},
        )

    return {"reported": True, "reporters": int(reporters), "warnings_sent": warnings_sent}


def _worker_lang(db: Session, phone: str) -> str:
    """The fake caller speaks the worker's language (Hindi unless the worker chose English)."""
    from app.models import Worker

    w = db.scalar(select(Worker).where(Worker.phone == phone))
    return "en-IN" if w is not None and w.language == "en-IN" else "hi-IN"


def create_scam_demo(db: Session, phone: str, scam_type: str) -> dict:
    """Create a fake scam SMS or scam call (with no safety word) for demo."""
    if scam_type == "sms":
        msg = Message(
            phone=phone,
            direction="out",
            sender=SCAM_DEMO_NUMBER,
            body=(
                "KaamLine Job Confirm: Pay Rs 500 registration fee on UPI now to lock your job! "
                f"Call {SCAM_DEMO_NUMBER}."
            ),
            language="en-IN",
            template="scam_demo",
        )
        db.add(msg)
        db.flush()
        log_event(db, "fraud_shield", "scam_demo_sms", {"phone": phone, "suspect": SCAM_DEMO_NUMBER})
        return {"type": "sms", "message_id": msg.id, "suspect_number": SCAM_DEMO_NUMBER}

    call = Call(
        phone=phone,
        direction="out",
        purpose="scam_demo",
        status="ringing",
        step="scam_1",
        context={"lang": _worker_lang(db, phone), "suspect_number": SCAM_DEMO_NUMBER},
    )
    db.add(call)
    db.flush()
    log_event(db, "fraud_shield", "scam_demo_call", {"phone": phone, "suspect": SCAM_DEMO_NUMBER})
    return {"type": "call", "call_id": call.id, "suspect_number": SCAM_DEMO_NUMBER}
