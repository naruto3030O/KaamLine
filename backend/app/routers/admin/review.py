from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import ApiError, current_admin
from app.core.db import get_db
from app.core.events import log_event
from app.models import Employer, Job
from app.routers.employer.jobs import job_out

router = APIRouter()


def _in_review_job(db: Session, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise ApiError("JOB_NOT_FOUND", "Job not found.", 404)
    if job.status != "in_review":
        raise ApiError("JOB_NOT_IN_REVIEW", "Only jobs under review can be approved or rejected.", 409)
    return job


@router.get("/review-queue")
def review_queue(db: Session = Depends(get_db), _: Employer = Depends(current_admin)):
    jobs = db.scalars(select(Job).where(Job.status == "in_review").order_by(Job.created_at, Job.id)).all()
    out = []
    for j in jobs:
        e = db.get(Employer, j.employer_id)
        out.append({**job_out(db, j), "employer": {
            "id": e.id, "business_name": e.business_name, "verification": e.verification, "trust_score": e.trust_score}})
    return out


@router.post("/jobs/{job_id}/approve")
def approve(job_id: int, db: Session = Depends(get_db), admin: Employer = Depends(current_admin)):
    job = _in_review_job(db, job_id)
    job.status, job.published_at = "published", datetime.now(timezone.utc)
    log_event(db, "listing_check", "admin_approved", {"admin_id": admin.id}, job_id=job.id)
    db.commit()  # matching and alerts for newly published jobs arrive in milestone A4
    return job_out(db, job)


@router.post("/jobs/{job_id}/reject")
def reject(job_id: int, body: dict = Body(default={}), db: Session = Depends(get_db),
           admin: Employer = Depends(current_admin)):
    job = _in_review_job(db, job_id)
    reason = str(body.get("reason") or "").strip()[:200]
    job.status = "rejected"
    job.risk_reasons = [*job.risk_reasons, f"Rejected by Kaam Line admin{': ' + reason if reason else '.'}"]
    log_event(db, "listing_check", "admin_rejected", {"admin_id": admin.id, "reason": reason}, job_id=job.id)
    db.commit()
    return job_out(db, job)
