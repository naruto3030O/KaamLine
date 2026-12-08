from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import ApiError, current_admin
from app.core.db import get_db
from app.models import Application, Complaint, Employer, Job, Worker
from app.services import complaints as svc
from app.services.matching import alert_job

router = APIRouter()


def _out(db: Session, c: Complaint) -> dict:
    app = db.get(Application, c.application_id)
    job, worker = db.get(Job, app.job_id), db.get(Worker, app.worker_id)
    emp = db.get(Employer, job.employer_id)
    return {"id": c.id, "kind": c.kind, "note": c.note, "status": c.status, "employer_reply": c.employer_reply,
            "created_at": c.created_at.isoformat(), "job_title": job.title, "job_code": job.job_code,
            "worker_name": worker.name,
            "money_complainants": svc.distinct_money_complainants(db, emp.id),
            "employer": {"id": emp.id, "business_name": emp.business_name, "verification": emp.verification,
                         "trust_score": emp.trust_score}}


@router.get("/complaints")
def list_complaints(status: str | None = None, db: Session = Depends(get_db), _: Employer = Depends(current_admin)):
    stmt = select(Complaint).order_by(Complaint.created_at.desc(), Complaint.id.desc())
    if status:
        stmt = stmt.where(Complaint.status == status)
    return [_out(db, c) for c in db.scalars(stmt)]


@router.post("/complaints/{complaint_id}/dismiss")
def dismiss(complaint_id: int, db: Session = Depends(get_db), admin: Employer = Depends(current_admin)):
    return _out(db, svc.set_complaint_status(db, complaint_id, "dismissed", admin.id))


@router.post("/complaints/{complaint_id}/resolve")
def resolve(complaint_id: int, db: Session = Depends(get_db), admin: Employer = Depends(current_admin)):
    return _out(db, svc.set_complaint_status(db, complaint_id, "resolved", admin.id))


def _employer(db: Session, employer_id: int) -> Employer:
    emp = db.get(Employer, employer_id)
    if emp is None or emp.role == "admin":
        raise ApiError("EMPLOYER_NOT_FOUND", "Employer not found.", 404)
    return emp


def _emp_out(e: Employer) -> dict:
    return {"id": e.id, "business_name": e.business_name, "verification": e.verification, "trust_score": e.trust_score}


@router.post("/employers/{employer_id}/verify")
def verify(employer_id: int, db: Session = Depends(get_db), admin: Employer = Depends(current_admin)):
    """Mark verified. On a suspended employer this restores the account and reopens the jobs the suspension closed."""
    emp = _employer(db, employer_id)
    reopened = svc.restore_employer(db, emp, admin.id)
    db.commit()
    for job_id in reopened:          # workers who appeared since the job was closed may now be alerted
        alert_job(db, job_id)
    return {**_emp_out(emp), "jobs_reopened": len(reopened)}


@router.post("/employers/{employer_id}/suspend")
def suspend(employer_id: int, db: Session = Depends(get_db), admin: Employer = Depends(current_admin)):
    emp = _employer(db, employer_id)
    if emp.verification != "suspended":
        svc.suspend_employer(db, emp, "Suspended by admin", admin.id)
        db.commit()
    return _emp_out(emp)
