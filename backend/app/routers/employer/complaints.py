from fastapi import APIRouter, Body, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import ApiError, current_employer
from app.core.db import get_db
from app.core.events import log_event
from app.models import Application, Complaint, Employer, Job

router = APIRouter()


def complaint_out(c: Complaint, job: Job) -> dict:
    """Employer view: what was reported and about which job. The worker's identity is never included."""
    return {"id": c.id, "kind": c.kind, "note": c.note, "status": c.status, "employer_reply": c.employer_reply,
            "created_at": c.created_at.isoformat(), "job_title": job.title, "job_code": job.job_code}


@router.get("/complaints")
def list_complaints(status: str | None = None, db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    stmt = (select(Complaint, Job).join(Application, Application.id == Complaint.application_id)
            .join(Job, Job.id == Application.job_id).where(Job.employer_id == emp.id)
            .order_by(Complaint.created_at.desc(), Complaint.id.desc()))
    if status:
        stmt = stmt.where(Complaint.status == status)
    return [complaint_out(c, j) for c, j in db.execute(stmt).all()]


@router.post("/complaints/{complaint_id}/reply")
def reply(complaint_id: int, body: dict = Body(...), db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    row = db.execute(select(Complaint, Job).join(Application, Application.id == Complaint.application_id)
                     .join(Job, Job.id == Application.job_id)
                     .where(Complaint.id == complaint_id, Job.employer_id == emp.id)).first()
    if row is None:
        raise ApiError("COMPLAINT_NOT_FOUND", "Complaint not found.", 404)
    c, job = row
    if c.status != "open":
        raise ApiError("COMPLAINT_NOT_OPEN", f"This complaint is already {c.status}.", 409)
    text = str(body.get("reply") or "").strip()
    if not 2 <= len(text) <= 1000:
        raise ApiError("VALIDATION", "Write a reply of 2 to 1000 characters.", 422)
    c.employer_reply = text
    log_event(db, "followup", "employer_replied", {"complaint_id": c.id}, job_id=job.id)
    db.commit()
    return complaint_out(c, job)
