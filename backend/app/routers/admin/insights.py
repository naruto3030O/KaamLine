"""Admin: impact metrics, live agent feed, fraud reports, employer verification list, worker ITI badge."""
from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import ApiError, current_admin
from app.core.db import get_db
from app.core.events import log_event
from app.models import AgentEvent, Application, Complaint, Employer, FraudReport, Job, Pincode, Worker
from app.services.metrics import all_metrics

router = APIRouter()


@router.get("/metrics")
def metrics(db: Session = Depends(get_db), _: Employer = Depends(current_admin)):
    return all_metrics(db)


# ------------------------------------------------------------------ live agent feed
def _first_name(name: str | None) -> str:
    return (name or "A worker").split()[0]


def _summary(e: AgentEvent, job: Job | None, worker: Worker | None) -> str:
    """One plain sentence per event. Never includes a phone number."""
    d, code = e.detail or {}, f"job {job.job_code}" if job else "a job"
    who = _first_name(worker.name) if worker else "A worker"
    s = {
        ("listing_check", "publish"): f"Listing check passed {code} (risk {d.get('score')}).",
        ("listing_check", "review"): f"Listing check sent {code} to admin review (risk {d.get('score')}).",
        ("listing_check", "reject"): f"Listing check blocked {code} (risk {d.get('score')}).",
        ("listing_check", "admin_approved"): f"Admin approved {code}.",
        ("listing_check", "admin_rejected"): f"Admin rejected {code}.",
        ("matching", "alert_sent"): f"Matching sent {code} to {who}, {d.get('distance_km')} km away.",
        ("matching", "alert_sent_as_choice"): f"Matching sent {code} to {who}, {d.get('distance_km')} km away, "
                                              f"in one pick-one SMS with {len(d.get('with_jobs') or [])} other job(s) on the same days.",
        ("matching", "job_matched"): f"Matching finished for {code}: {d.get('alerts_sent')} worker(s) alerted.",
        ("matching", "worker_matched"): f"Matching found {d.get('alerts_sent')} open job(s) for {who}.",
        ("matching", "alerting_stopped_openings_filled"): f"All openings in {code} are filled, so alerts stopped.",
        ("matching", "job_closed"): f"Employer closed {code}.",
        ("consent", "consent_and_apply"): f"{who} pressed 1: consent recorded, applied to {code}.",
        ("consent", "alert_declined"): f"{who} said no to {code}.",
        ("consent", "worker_withdrew"): f"{who} withdrew from {code}.",
        ("consent", "screening_invited"): f"{who} invited for screening for {code}.",
        ("consent", "screening_confirmed"): f"{who} confirmed the screening for {code}.",
        ("consent", "hired"): f"{who} hired for {code} at ₹{d.get('agreed_daily_wage')}/day; wage receipt sent.",
        ("consent", "rejected"): f"{who} was not selected for {code}.",
        ("consent", "work_ended"): f"Work on {code} ended for {who} ({str(d.get('status', '')).replace('_', ' ')}).",
        ("followup", "outcome_recorded"): f"Follow-up: {who} answered '{str(d.get('outcome', '')).replace('_', ' ')}' about {code}.",
        ("followup", "complaint_filed"): f"Complaint filed about {code}: {str(d.get('kind', '')).replace('_', ' ')}.",
        ("followup", "employer_replied"): f"Employer replied to a complaint about {code}.",
        ("followup", "complaint_resolved"): f"Admin resolved a complaint about {code}.",
        ("followup", "complaint_dismissed"): f"Admin dismissed a complaint about {code}.",
        ("followup", "employer_suspended"): f"Employer suspended ({d.get('reason')}); {d.get('jobs_closed')} job(s) closed.",
        ("followup", "employer_verified"): "Admin verified an employer"
                                          + (f"; {len(d.get('reopened_job_ids') or [])} job(s) reopened." if d.get("reopened_job_ids") else "."),
        ("signup", "iti_verified"): f"Admin marked {who} as ITI verified.",
    }.get((e.agent, e.action))
    return s or f"{e.agent.replace('_', ' ').capitalize()}: {e.action.replace('_', ' ')}."


@router.get("/agent-events")
def agent_events(after: int | None = Query(default=None, ge=0), limit: int = Query(default=50, ge=1, le=200),
                 db: Session = Depends(get_db), _: Employer = Depends(current_admin)):
    """Without `after`: the latest events. With `after`: only newer ones (poll with the last id you have)."""
    if after is None:
        rows = list(reversed(db.scalars(select(AgentEvent).order_by(AgentEvent.id.desc()).limit(limit)).all()))
    else:
        rows = db.scalars(select(AgentEvent).where(AgentEvent.id > after).order_by(AgentEvent.id).limit(limit)).all()
    out = []
    for e in rows:
        job = db.get(Job, e.job_id) if e.job_id else None
        worker = db.get(Worker, e.worker_id) if e.worker_id else None
        out.append({"id": e.id, "agent": e.agent, "action": e.action, "created_at": e.created_at.isoformat(),
                    "job_code": job.job_code if job else None, "summary": _summary(e, job, worker)})
    return out


# ------------------------------------------------------------------ fraud reports (written by B's fraud shield)
@router.get("/fraud-reports")
def fraud_reports(db: Session = Depends(get_db), _: Employer = Depends(current_admin)):
    per_number = dict(db.execute(select(FraudReport.suspect_number, func.count(FraudReport.id))
                                 .group_by(FraudReport.suspect_number)).all())
    rows = db.execute(select(FraudReport, Worker).join(Worker, Worker.id == FraudReport.worker_id)
                      .order_by(FraudReport.created_at.desc(), FraudReport.id.desc())).all()
    return [{"id": f.id, "suspect_number": f.suspect_number, "note": f.note, "created_at": f.created_at.isoformat(),
             "reported_by": _first_name(w.name), "reports_for_number": per_number[f.suspect_number]} for f, w in rows]


# ------------------------------------------------------------------ employers (verification)
@router.get("/employers")
def employers(verification: str | None = None, db: Session = Depends(get_db), _: Employer = Depends(current_admin)):
    stmt = select(Employer).where(Employer.role == "employer").order_by(Employer.created_at.desc(), Employer.id.desc())
    if verification:
        stmt = stmt.where(Employer.verification == verification)
    out = []
    for e in db.scalars(stmt):
        jobs = db.scalar(select(func.count(Job.id)).where(Job.employer_id == e.id, Job.status == "published"))
        open_c = db.scalar(select(func.count(Complaint.id)).join(Application, Application.id == Complaint.application_id)
                           .join(Job, Job.id == Application.job_id).where(Job.employer_id == e.id, Complaint.status == "open"))
        out.append({"id": e.id, "business_name": e.business_name, "contact_name": e.contact_name, "email": e.email,
                    "phone": e.phone, "udyam_or_gst": e.udyam_or_gst, "verification": e.verification,
                    "trust_score": e.trust_score, "created_at": e.created_at.isoformat(),
                    "open_jobs": jobs, "open_complaints": open_c})
    return out


# ------------------------------------------------------------------ workers (ITI badge)
@router.get("/workers")
def workers(q: str = Query(default="", max_length=40), db: Session = Depends(get_db), _: Employer = Depends(current_admin)):
    """Search by name, or by the last digits of the phone number."""
    q = q.strip()
    if len(q) < 2:
        return []
    esc = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = db.scalars(select(Worker).where((Worker.name.ilike(f"%{esc}%")) | (Worker.phone.like(f"%{esc}")))
                      .order_by(Worker.name).limit(20)).all()
    return [{"id": w.id, "name": w.name, "phone": w.phone, "status": w.status, "skills": w.categories,
             "village": db.get(Pincode, w.pincode).village if w.pincode else None, "iti_verified": w.iti_verified}
            for w in rows]


@router.post("/workers/{worker_id}/iti-verify")
def iti_verify(worker_id: int, body: dict = Body(default={}), db: Session = Depends(get_db),
               admin: Employer = Depends(current_admin)):
    """Set the ITI badge (an ITI partner checked the worker's skills). Send {"verified": false} to undo a mistake."""
    w = db.get(Worker, worker_id)
    if w is None:
        raise ApiError("WORKER_NOT_FOUND", "Worker not found.", 404)
    w.iti_verified = body.get("verified", True) is not False
    log_event(db, "signup", "iti_verified" if w.iti_verified else "iti_unverified", {"by_admin": admin.id}, worker_id=w.id)
    db.commit()
    return {"id": w.id, "name": w.name, "iti_verified": w.iti_verified}
