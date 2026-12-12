"""Complaints, trust score and auto-suspend (README_A 1.6).

Trust score: start 60. Verified +20. Each job finished "all good" +5. Each OPEN complaint: paid_less or unsafe -10,
not_paid or asked_money -20. Clamped 0 to 100. Resolved and dismissed complaints no longer count.
Below POST_MIN_TRUST (60) an employer cannot post or publish jobs. Everyone starts on the line, so only open
complaints push an employer below it; an admin resolving or dismissing them lifts the block.
Two different workers with open money complaints: suspend the employer, close their jobs, send to admin.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import ApiError
from app.core.events import log_event
from app.models import AgentEvent, Application, Complaint, Employer, FollowUp, Job

log = logging.getLogger(__name__)

BASE_SCORE = 60
POST_MIN_TRUST = 60
VERIFIED_BONUS = 20
ALL_GOOD_BONUS = 5
COMPLAINT_PENALTY = {"paid_less": 10, "unsafe": 10, "not_paid": 20, "asked_money": 20, "other": 0}
# "Money complaints" for the auto-suspend rule. paid_less counts: being underpaid is a money problem.
MONEY_KINDS = ("paid_less", "not_paid", "asked_money")
SUSPEND_AT_DISTINCT_WORKERS = 2
FOLLOWUP_KINDS = ("day3", "day30", "job_end")
OUTCOMES = ("all_good", "paid_less", "not_paid", "unsafe", "left", "other")
OUTCOME_TO_COMPLAINT = {"paid_less": "paid_less", "not_paid": "not_paid", "unsafe": "unsafe", "other": "other"}
WORKED_STATUSES = ("hired", "completed", "left_early")


def _bad(message: str) -> ApiError:
    return ApiError("VALIDATION", message, 422)


# ------------------------------------------------------------------ trust score
def _open_complaints(db: Session, employer_id: int):
    return (select(Complaint).join(Application, Application.id == Complaint.application_id)
            .join(Job, Job.id == Application.job_id).where(Job.employer_id == employer_id, Complaint.status == "open"))


def compute_trust(db: Session, employer: Employer) -> int:
    score = BASE_SCORE + (VERIFIED_BONUS if employer.verification == "verified" else 0)
    good = db.scalar(select(func.count(FollowUp.id)).join(Application, Application.id == FollowUp.application_id)
                     .join(Job, Job.id == Application.job_id)
                     .where(Job.employer_id == employer.id, FollowUp.kind == "job_end", FollowUp.outcome == "all_good"))
    score += ALL_GOOD_BONUS * (good or 0)
    for c in db.scalars(_open_complaints(db, employer.id)):
        score -= COMPLAINT_PENALTY.get(c.kind, 0)
    return max(0, min(100, score))


def refresh_trust(db: Session, employer: Employer) -> int:
    employer.trust_score = compute_trust(db, employer)
    return employer.trust_score


# ------------------------------------------------------------------ suspension
def distinct_money_complainants(db: Session, employer_id: int) -> int:
    return db.scalar(select(func.count(func.distinct(Application.worker_id)))
                     .select_from(Complaint).join(Application, Application.id == Complaint.application_id)
                     .join(Job, Job.id == Application.job_id)
                     .where(Job.employer_id == employer_id, Complaint.status == "open", Complaint.kind.in_(MONEY_KINDS))) or 0


def suspend_employer(db: Session, employer: Employer, reason: str, actor_admin_id: int | None = None) -> None:
    """Suspend, close published jobs, take unfinished reviews off the queue. Caller commits."""
    employer.verification = "suspended"
    closed_ids: list[int] = []
    rejected = 0
    for job in db.scalars(select(Job).where(Job.employer_id == employer.id, Job.status.in_(("published", "in_review")))):
        if job.status == "published":
            job.status = "closed"
            closed_ids.append(job.id)
        else:
            job.status, rejected = "rejected", rejected + 1
            job.risk_reasons = [*job.risk_reasons, "Employer account suspended."]
    refresh_trust(db, employer)
    # closed_job_ids lets a later restore reopen exactly these jobs, and no others.
    log_event(db, "followup", "employer_suspended",
              {"employer_id": employer.id, "reason": reason, "jobs_closed": len(closed_ids), "closed_job_ids": closed_ids,
               "reviews_rejected": rejected, "by_admin": actor_admin_id, "needs_admin_attention": actor_admin_id is None})


def restore_employer(db: Session, employer: Employer, admin_id: int) -> list[int]:
    """Admin marks the employer verified. If they were suspended, reopen the jobs that the suspension closed
    (only those still closed and not past their end date). Returns the reopened job ids. Caller commits."""
    was = employer.verification
    employer.verification = "verified"
    reopened: list[int] = []
    if was == "suspended":
        last = db.scalar(select(AgentEvent).where(AgentEvent.action == "employer_suspended",
                                                  AgentEvent.detail["employer_id"].astext == str(employer.id))
                         .order_by(AgentEvent.id.desc()).limit(1))
        today = datetime.now(timezone.utc).date()
        for job_id in (last.detail.get("closed_job_ids", []) if last else []):
            job = db.get(Job, job_id)
            if job is not None and job.status == "closed" and (job.end_date is None or job.end_date >= today):
                job.status = "published"
                reopened.append(job.id)
    refresh_trust(db, employer)
    log_event(db, "followup", "employer_verified",
              {"employer_id": employer.id, "was": was, "by_admin": admin_id, "reopened_job_ids": reopened})
    return reopened


def check_auto_suspend(db: Session, employer: Employer) -> bool:
    if employer.verification == "suspended" or employer.role == "admin":
        return False
    if distinct_money_complainants(db, employer.id) >= SUSPEND_AT_DISTINCT_WORKERS:
        suspend_employer(db, employer, "Open money complaints from two different workers")
        return True
    return False


# ------------------------------------------------------------------ filing complaints and recording outcomes
def _application_and_employer(db: Session, application_id: int) -> tuple[Application, Job, Employer]:
    app = db.get(Application, application_id, populate_existing=True)
    if app is None:
        raise ApiError("APPLICATION_NOT_FOUND", "Application not found.", 404)
    job = db.get(Job, app.job_id)
    return app, job, db.get(Employer, job.employer_id)


def _must_have_worked(app: Application) -> None:
    """Only a worker who was actually hired can report on the work (stops cheap fake complaints)."""
    if app.status not in WORKED_STATUSES:
        raise ApiError("NOT_HIRED", "Only a worker who was hired for this job can report on it.", 409)


def _file(db: Session, app: Application, job: Job, kind: str, note: str | None) -> Complaint | None:
    dup = db.scalar(select(Complaint.id).where(Complaint.application_id == app.id, Complaint.kind == kind, Complaint.status == "open"))
    if dup:
        return None                                   # the worker already has this open complaint
    c = Complaint(application_id=app.id, kind=kind, note=(note or None) and note.strip()[:1000], status="open")
    db.add(c)
    db.flush()
    log_event(db, "followup", "complaint_filed", {"complaint_id": c.id, "kind": kind}, job_id=job.id, worker_id=app.worker_id)
    return c


def file_complaint(db: Session, application_id: int, kind: str, note: str | None = None) -> Complaint | None:
    """File a complaint directly (for example asked_money, which is not a follow-up answer). Commits."""
    if kind not in COMPLAINT_PENALTY:
        raise _bad("Unknown complaint kind.")
    app, job, employer = _application_and_employer(db, application_id)
    _must_have_worked(app)
    c = _file(db, app, job, kind, note)
    refresh_trust(db, employer)
    check_auto_suspend(db, employer)
    db.commit()
    return c


def record_outcome(db: Session, application_id: int, kind: str, outcome: str, note: str | None) -> None:
    """A follow-up was answered. Updates follow_ups, files a complaint if it was a problem, updates trust. Commits."""
    if kind not in FOLLOWUP_KINDS:
        raise _bad("Unknown follow-up kind.")
    if outcome not in OUTCOMES:
        raise _bad("Unknown outcome.")
    app, job, employer = _application_and_employer(db, application_id)
    _must_have_worked(app)
    fu = db.scalar(select(FollowUp).where(FollowUp.application_id == application_id, FollowUp.kind == kind))
    now = datetime.now(timezone.utc)
    if fu is None:
        fu = FollowUp(application_id=application_id, kind=kind, due_at=now)
        db.add(fu)
    fu.outcome, fu.note, fu.answered_at = outcome, (note or None), now
    db.flush()
    log_event(db, "followup", "outcome_recorded", {"application_id": application_id, "kind": kind, "outcome": outcome},
              job_id=job.id, worker_id=app.worker_id)
    if outcome in OUTCOME_TO_COMPLAINT:
        _file(db, app, job, OUTCOME_TO_COMPLAINT[outcome], note)
    refresh_trust(db, employer)
    check_auto_suspend(db, employer)
    db.commit()


# ------------------------------------------------------------------ admin actions on complaints
def set_complaint_status(db: Session, complaint_id: int, status: str, admin_id: int) -> Complaint:
    """Admin resolves or dismisses an open complaint. The employer's trust score is recalculated. Commits."""
    c = db.get(Complaint, complaint_id)
    if c is None:
        raise ApiError("COMPLAINT_NOT_FOUND", "Complaint not found.", 404)
    if c.status != "open":
        raise ApiError("COMPLAINT_NOT_OPEN", f"This complaint is already {c.status}.", 409)
    c.status = status
    app, job, employer = _application_and_employer(db, c.application_id)
    refresh_trust(db, employer)
    log_event(db, "followup", f"complaint_{status}", {"complaint_id": c.id, "by_admin": admin_id}, job_id=job.id)
    db.commit()
    return c
