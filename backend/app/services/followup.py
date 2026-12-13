"""Follow-up scheduling (day3, day30, job_end) and demo runner."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.events import log_event
from app.models import AgentEvent, Application, Call, Employer, FollowUp, Job, Message, Worker
from app.services import sms


def _ensure_followup(db: Session, application_id: int, kind: str, due_at: datetime) -> FollowUp:
    existing = db.scalar(
        select(FollowUp).where(FollowUp.application_id == application_id, FollowUp.kind == kind)
    )
    if existing is not None:
        return existing
    fu = FollowUp(application_id=application_id, kind=kind, due_at=due_at)
    db.add(fu)
    db.flush()
    return fu


def on_hired(db: Session, application_id: int) -> None:
    """Schedules day3 and day30 follow-ups (after first payday for monthly jobs)."""
    now = datetime.now(timezone.utc)
    _ensure_followup(db, application_id, "day3", now + timedelta(days=3))
    day30_due = now + timedelta(days=30)
    app_row = db.get(Application, application_id)
    job = db.get(Job, app_row.job_id) if app_row else None
    if job is not None and getattr(job, "pay_unit", "day") == "month" and job.start_date:
        start_dt = datetime.combine(job.start_date, datetime.min.time(), tzinfo=timezone.utc)
        day30_due = max(day30_due, start_dt + timedelta(days=31))
    _ensure_followup(db, application_id, "day30", day30_due)
    log_event(db, "followup", "scheduled_followups", {"application_id": application_id})


def _trigger_followup_contact(db: Session, fu: FollowUp) -> bool:
    app_row = db.get(Application, fu.application_id)
    if app_row is None:
        return False
    worker = db.get(Worker, app_row.worker_id)
    job = db.get(Job, app_row.job_id)
    if worker is None or job is None or worker.status == "deleted":
        return False
    emp = db.get(Employer, job.employer_id)
    business = emp.business_name if emp else "Employer"
    wage = app_row.agreed_daily_wage or job.daily_wage

    tpl = "screening_checkin" if fu.kind == "screening_checkin" else "followup_check"
    sms.send_sms(
        db,
        worker.phone,
        tpl,
        worker.language,
        {"business": business, "number": settings.KAAMLINE_NUMBER},
        job_id=job.id,
        application_id=app_row.id,
    )

    already_ringing = db.scalar(
        select(Call).where(Call.phone == worker.phone, Call.status == "ringing").limit(1)
    )
    if already_ringing is None:
        db.add(
            Call(
                phone=worker.phone,
                direction="out",
                purpose="followup",
                status="ringing",
                step="followup_wage",
                context={
                    "lang": worker.language,
                    "application_id": app_row.id,
                    "kind": fu.kind,
                    "wage": wage,
                    "safety_word": worker.safety_word or "",
                },
            )
        )
        db.flush()

    log_event(
        db,
        "followup",
        "followup_triggered",
        {"application_id": app_row.id, "kind": fu.kind},
        job_id=job.id,
        worker_id=worker.id,
    )
    return True


def on_job_ended(db: Session, application_id: int) -> None:
    """Sends feedback SMS and rings the worker."""
    fu = _ensure_followup(db, application_id, "job_end", datetime.now(timezone.utc))
    _trigger_followup_contact(db, fu)


def run_due_followups(db: Session, force_all: bool = False) -> int:
    """Trigger all due (or all unanswered when force_all=True) follow-ups and screening check-ins."""
    now = datetime.now(timezone.utc)
    q = select(FollowUp).where(FollowUp.answered_at.is_(None))
    if not force_all:
        q = q.where(FollowUp.due_at <= now)
    rows = db.scalars(q.order_by(FollowUp.due_at.asc())).all()

    count = 0
    for fu in rows:
        if _trigger_followup_contact(db, fu):
            count += 1

    # Also trigger due 2-hour screening safety check-ins scheduled on screening confirmation.
    scheduled = db.scalars(
        select(AgentEvent)
        .where(AgentEvent.agent == "followup", AgentEvent.action == "screening_checkin_scheduled")
        .order_by(AgentEvent.id.asc())
    ).all()
    for ev in scheduled:
        detail = ev.detail or {}
        app_id = detail.get("application_id")
        due_raw = detail.get("due_at")
        if not app_id:
            continue
        if not force_all and due_raw:
            try:
                if datetime.fromisoformat(str(due_raw)) > now:
                    continue
            except ValueError:
                pass
        already_sent = db.scalar(
            select(Message.id).where(
                Message.application_id == int(app_id),
                Message.template == "screening_checkin",
            ).limit(1)
        )
        if already_sent is not None:
            continue
        app_row = db.get(Application, int(app_id))
        if app_row is None:
            continue
        worker = db.get(Worker, app_row.worker_id)
        job = db.get(Job, app_row.job_id)
        if worker is None or job is None or worker.status == "deleted":
            continue
        emp = db.get(Employer, job.employer_id)
        business = emp.business_name if emp else "Employer"
        sms.send_sms(
            db,
            worker.phone,
            "screening_checkin",
            worker.language,
            {"business": business},
            job_id=job.id,
            application_id=app_row.id,
        )
        count += 1
    return count
