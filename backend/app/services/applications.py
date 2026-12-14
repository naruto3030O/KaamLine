"""Applications: consent first, application second, in one transaction. Worker-side entry points are called by B."""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import ApiError
from app.core.events import log_event
from app.models import Application, ConsentLog, Employer, Job, JobAlert, Worker
from app.services import followup, pay, sms
# Module import, not 'from matching import openings_left': B's sms.py imports this module, and matching.py
# imports sms.py, so the name may not exist yet while the modules load (circular import).
from app.services import matching

log = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))        # India has no daylight saving
SHARES_PHONE = ("screening", "hired", "completed", "left_early")   # statuses where the employer may see the phone


def _err(code: str, message: str, status: int = 409) -> ApiError:
    return ApiError(code, message, status)


def _notify(db: Session, phone: str, template: str, lang: str, params: dict, job_id: int, application_id: int) -> None:
    """An SMS problem must never undo a status change that already happened."""
    try:
        sms.send_sms(db, phone, template, lang, params, job_id=job_id, application_id=application_id)
    except Exception:
        log.exception("SMS %s failed for application %s", template, application_id)


# ------------------------------------------------------------------ worker side (called by B)
def apply(db: Session, worker_id: int, job_id: int, channel: str) -> Application:
    """Worker pressed 1. Writes consent_log, then the application, in one transaction.

    Raises JOB_CLOSED, NOT_ALERTED or ALREADY_APPLIED."""
    worker = db.get(Worker, worker_id, populate_existing=True)
    job = db.get(Job, job_id, populate_existing=True)
    if worker is None or worker.status != "active":
        raise _err("WORKER_NOT_ACTIVE", "This worker cannot apply.", 403)
    if job is None or job.status != "published" or matching.openings_left(db, job) <= 0:
        raise _err("JOB_CLOSED", "This job is closed.")
    if job.apply_by and job.apply_by < datetime.now(IST).date():
        raise _err("JOB_CLOSED", f"Applications for this job closed on {job.apply_by:%d %b}.")
    alert = db.scalar(select(JobAlert).where(JobAlert.job_id == job_id, JobAlert.worker_id == worker_id))
    if alert is None:
        raise _err("NOT_ALERTED", "This job was not sent to this worker.")
    if db.scalar(select(Application.id).where(Application.job_id == job_id, Application.worker_id == worker_id)):
        raise _err("ALREADY_APPLIED", "Already applied to this job.")
    conflict = matching.hired_conflict(db, worker, job)
    if conflict is not None:
        raise _err(
            "ALREADY_HIRED",
            f"You are already hired for job {conflict['job_code']} ({conflict['title']}). Finish that work before applying to another job.",
        )
    try:
        db.add(ConsentLog(worker_id=worker_id, job_id=job_id, purpose="share_with_employer", channel=channel))
        db.flush()                                              # consent first
        application = Application(job_id=job_id, worker_id=worker_id, channel=channel, status="applied")
        db.add(application)
        alert.response = "applied"
        log_event(db, "consent", "consent_and_apply", {"channel": channel}, job_id=job_id, worker_id=worker_id)
        db.commit()                                             # both rows or neither
    except IntegrityError:
        db.rollback()
        raise _err("ALREADY_APPLIED", "Already applied to this job.")
    except Exception:
        db.rollback()
        raise
    employer = db.get(Employer, job.employer_id)
    _notify(
        db,
        worker.phone,
        "applied",
        worker.language,
        {
            "job_code": job.job_code,
            "business": employer.business_name,
            "title": job.title,
            "place": matching.place_name(db, job),
            "wage": job.daily_wage,
            "pay_unit": getattr(job, "pay_unit", "day"),
            "monthly_salary": getattr(job, "monthly_salary", None),
            "pay": matching.pay_words(job, worker.language),
            "hours": f"{float(job.hours_per_day):g}",
            "days": job.days_per_week,
        },
        job_id,
        application.id,
    )
    db.commit()
    return application


def decline(db: Session, worker_id: int, job_id: int) -> None:
    """Worker pressed 2 (job alert: not interested; screening invite: I cannot come). Safe to call twice."""
    app = db.scalar(select(Application).where(Application.job_id == job_id, Application.worker_id == worker_id))
    if app is not None:
        if app.status in ("applied", "screening"):
            app.status = "withdrawn"
            log_event(db, "consent", "worker_withdrew", {"application_id": app.id}, job_id=job_id, worker_id=worker_id)
    else:
        alert = db.scalar(select(JobAlert).where(JobAlert.job_id == job_id, JobAlert.worker_id == worker_id))
        if alert is not None and alert.response is None:
            alert.response = "declined"
            log_event(db, "consent", "alert_declined", {}, job_id=job_id, worker_id=worker_id)
    db.commit()


def confirm_screening(db: Session, application_id: int) -> None:
    """Worker replied 1 to the screening invite ("I will come")."""
    app = db.get(Application, application_id, populate_existing=True)
    if app is None:
        raise _err("APPLICATION_NOT_FOUND", "Application not found.", 404)
    if app.status != "screening":
        raise _err("INVALID_STATUS", "There is no screening invitation to confirm.")
    log_event(db, "consent", "screening_confirmed", {"application_id": app.id}, job_id=app.job_id, worker_id=app.worker_id)
    db.commit()


# ------------------------------------------------------------------ employer side (called by the employer router)
def invite_to_screening(db: Session, app: Application, job: Job, employer: Employer, screening_at, place: str) -> None:
    if app.status not in ("applied", "screening"):
        raise _err("INVALID_STATUS", f"Cannot invite a worker whose application is {app.status}.")
    if job.status != "published":
        raise _err("JOB_CLOSED", "This job is no longer open.")
    app.status, app.screening_at, app.screening_place = "screening", screening_at, place
    log_event(db, "consent", "screening_invited", {"application_id": app.id}, job_id=job.id, worker_id=app.worker_id)
    worker = db.get(Worker, app.worker_id)
    when = screening_at.astimezone(IST).strftime("%d %b, %I:%M %p")
    _notify(db, worker.phone, "screening_invite", worker.language,
            {"business": employer.business_name, "date_time": when, "place": place}, job.id, app.id)
    db.commit()


def hire(db: Session, app: Application, job: Job, employer: Employer, agreed_daily_wage: int | None = None,
         agreed_monthly_salary: int | None = None) -> None:
    """Daily jobs agree a daily wage, monthly jobs a monthly salary (its per-day value is stored too)."""
    from datetime import datetime
    if app.status != "screening":
        raise _err("INVALID_STATUS", "A worker can be hired only after the screening invitation.")
    if job.pay_unit == "month":
        if not agreed_monthly_salary:
            raise _err("VALIDATION", "Enter the agreed monthly salary in whole rupees.", 422)
        if agreed_monthly_salary < (job.monthly_salary or 0):
            raise _err("WAGE_BELOW_POSTED", f"The agreed salary cannot be below the posted ₹{job.monthly_salary} a month.", 422)
        agreed_daily_wage = pay.per_day(agreed_monthly_salary, job.days_per_week)
    elif not agreed_daily_wage:
        raise _err("VALIDATION", "Enter the agreed daily wage in whole rupees.", 422)
    elif agreed_daily_wage < job.daily_wage:
        raise _err("WAGE_BELOW_POSTED", f"The agreed wage cannot be below the posted wage of ₹{job.daily_wage}.", 422)
    if matching.openings_left(db, job) <= 0:
        raise _err("OPENINGS_FILLED", "All openings for this job are filled.")
    app.status, app.agreed_daily_wage, app.hired_at = "hired", agreed_daily_wage, datetime.now(timezone.utc)
    app.agreed_monthly_salary = agreed_monthly_salary if job.pay_unit == "month" else None
    log_event(db, "consent", "hired", {"application_id": app.id, "agreed_daily_wage": agreed_daily_wage},
              job_id=job.id, worker_id=app.worker_id)
    worker = db.get(Worker, app.worker_id)
    _notify(db, worker.phone, "hired_receipt", worker.language,
            {"business": employer.business_name, "wage": agreed_daily_wage, "hours": float(job.hours_per_day),
             "pay_cycle": job.pay_cycle, "start_date": job.start_date.isoformat(),
             "pay_unit": job.pay_unit, "monthly_salary": app.agreed_monthly_salary,
             "pay": pay.pay_text(job.pay_unit, agreed_daily_wage, app.agreed_monthly_salary),
             "payment_method": job.payment_method or "", "job_length": job.job_length}, job.id, app.id)
    db.commit()
    try:
        followup.on_hired(db, app.id)
    except Exception:
        log.exception("followup.on_hired failed for application %s", app.id)


def reject(db: Session, app: Application, job: Job) -> None:
    if app.status not in ("applied", "screening"):
        raise _err("INVALID_STATUS", f"Cannot reject an application that is {app.status}.")
    app.status = "rejected"
    log_event(db, "consent", "rejected", {"application_id": app.id}, job_id=job.id, worker_id=app.worker_id)
    worker = db.get(Worker, app.worker_id)
    _notify(db, worker.phone, "rejected", worker.language, {"job_code": job.job_code}, job.id, app.id)
    db.commit()


def end_work(db: Session, app: Application, job: Job, left_early: bool = False) -> None:
    from datetime import datetime
    if app.status != "hired":
        raise _err("INVALID_STATUS", "Only a hired worker's work can be marked finished.")
    app.status, app.ended_at = ("left_early" if left_early else "completed"), datetime.now(timezone.utc)
    log_event(db, "consent", "work_ended", {"application_id": app.id, "status": app.status}, job_id=job.id, worker_id=app.worker_id)
    db.commit()
    try:
        followup.on_job_ended(db, app.id)
    except Exception:
        log.exception("followup.on_job_ended failed for application %s", app.id)
