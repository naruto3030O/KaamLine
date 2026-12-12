from datetime import datetime

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.auth import ApiError, current_employer
from app.core.db import get_db
from app.models import Application, Employer, Job, JobAlert, Pincode, Worker
from app.services import applications as svc
from app.services.listing_check import short_text_problems

router = APIRouter()
STATUSES = ("applied", "screening", "hired", "rejected", "withdrawn", "completed", "left_early")


def _own(db: Session, emp: Employer, app_id: int) -> tuple[Application, Job]:
    """An application is reachable only through a job that belongs to the logged-in employer."""
    row = db.execute(select(Application, Job).join(Job, Job.id == Application.job_id)
                     .where(Application.id == app_id, Job.employer_id == emp.id)).first()
    if row is None:
        raise ApiError("APPLICATION_NOT_FOUND", "Applicant not found.", 404)
    return row[0], row[1]


def _writable(emp: Employer) -> None:
    if emp.verification == "suspended":
        raise ApiError("EMPLOYER_SUSPENDED", "Your account is suspended.", 403)


def _screening_confirmed(db: Session, app: Application) -> bool:
    if app.status != "screening":            # only an open invitation can be confirmed; skip the query otherwise
        return False
    last = db.execute(text("SELECT action FROM agent_events WHERE agent='consent' AND job_id=:j AND worker_id=:w "
                           "AND action IN ('screening_invited','screening_confirmed') ORDER BY id DESC LIMIT 1"),
                      {"j": app.job_id, "w": app.worker_id}).scalar()
    return app.status == "screening" and last == "screening_confirmed"


def applicant_out(db: Session, app: Application, job: Job, worker: Worker, alert: JobAlert | None) -> dict:
    """What an employer may see. Never the worker's id, address, language or safety word. Phone only from screening on."""
    village = db.get(Pincode, worker.pincode).village if worker.pincode else None
    return {
        "id": app.id, "job_id": job.id, "job_title": job.title, "job_code": job.job_code, "job_daily_wage": job.daily_wage, "status": app.status,
        "name": worker.name, "village": village, "distance_km": float(alert.distance_km) if alert else None,
        "skills": worker.categories, "iti_verified": worker.iti_verified,
        "why_matched": alert.match_reason if alert else None,
        "phone": worker.phone if app.status in svc.SHARES_PHONE else None,
        "applied_at": app.created_at.isoformat(),
        "screening_at": app.screening_at.isoformat() if app.screening_at else None,
        "screening_place": app.screening_place, "screening_confirmed": _screening_confirmed(db, app),
        "agreed_daily_wage": app.agreed_daily_wage, "agreed_monthly_salary": app.agreed_monthly_salary,
        "job_pay_unit": job.pay_unit, "job_monthly_salary": job.monthly_salary,
        "hired_at": app.hired_at.isoformat() if app.hired_at else None,
        "ended_at": app.ended_at.isoformat() if app.ended_at else None,
    }


def _one(db: Session, app_id: int, emp: Employer) -> dict:
    app, job = _own(db, emp, app_id)
    alert = db.scalar(select(JobAlert).where(JobAlert.job_id == job.id, JobAlert.worker_id == app.worker_id))
    return applicant_out(db, app, job, db.get(Worker, app.worker_id), alert)


@router.get("/applications")
def list_applications(job_id: int | None = None, status: str | None = Query(default=None),
                      db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    """Starts from applications, so only workers who pressed 1 can ever appear."""
    if status is not None and status not in STATUSES:
        raise ApiError("VALIDATION", "Unknown status.", 422)
    stmt = (select(Application, Job, Worker, JobAlert)
            .join(Job, Job.id == Application.job_id).join(Worker, Worker.id == Application.worker_id)
            .outerjoin(JobAlert, (JobAlert.job_id == Application.job_id) & (JobAlert.worker_id == Application.worker_id))
            .where(Job.employer_id == emp.id).order_by(Application.created_at.desc(), Application.id.desc()))
    if job_id is not None:
        stmt = stmt.where(Application.job_id == job_id)
    if status is not None:
        stmt = stmt.where(Application.status == status)
    return [applicant_out(db, a, j, w, al) for a, j, w, al in db.execute(stmt).all()]


@router.post("/applications/{app_id}/screening")
def invite(app_id: int, body: dict = Body(...), db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    _writable(emp)
    app, job = _own(db, emp, app_id)
    try:
        when = datetime.fromisoformat(str(body.get("screening_at", "")).replace("Z", "+00:00"))
    except ValueError:
        raise ApiError("VALIDATION", "Choose a valid date and time for the screening.", 422)
    if when.tzinfo is None:
        when = when.replace(tzinfo=svc.IST)
    if when <= datetime.now(when.tzinfo):
        raise ApiError("VALIDATION", "The screening time must be in the future.", 422)
    place = str(body.get("place") or "").strip()
    if not 3 <= len(place) <= 200:
        raise ApiError("VALIDATION", "Enter the place for the screening (3 to 200 characters).", 422)
    if short_text_problems(place):   # the place goes straight into the worker's SMS
        raise ApiError("VALIDATION", "The place cannot contain phone numbers, links or requests for money.", 422)
    svc.invite_to_screening(db, app, job, emp, when, place)
    return _one(db, app_id, emp)


@router.post("/applications/{app_id}/hire")
def hire(app_id: int, body: dict = Body(...), db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    _writable(emp)
    app, job = _own(db, emp, app_id)
    def whole(key):
        v = body.get(key)
        if v is None:
            return None
        if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
            raise ApiError("VALIDATION", "Enter the agreed pay in whole rupees.", 422)
        return v
    svc.hire(db, app, job, emp, whole("agreed_daily_wage"), whole("agreed_monthly_salary"))
    return _one(db, app_id, emp)


@router.post("/applications/{app_id}/reject")
def reject(app_id: int, db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    _writable(emp)
    app, job = _own(db, emp, app_id)
    svc.reject(db, app, job)
    return _one(db, app_id, emp)


@router.post("/applications/{app_id}/end")
def end(app_id: int, body: dict = Body(default={}), db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    _writable(emp)
    app, job = _own(db, emp, app_id)
    svc.end_work(db, app, job, left_early=body.get("left_early") is True)
    return _one(db, app_id, emp)
