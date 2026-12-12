"""Matching agent: finds workers for a published job (and jobs for a worker), records alerts, sends the SMS.

Matching uses only distance, work type, expected wage and the 18+ flag. No gender, caste or religion is ever collected.
Functions that alert (alert_job, alert_worker) commit their own work: each is a complete unit of action.
"""
import logging

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.events import log_event
from app.models import Employer, Job, JobAlert, Pincode, Worker
from app.services import pay, sms

log = logging.getLogger(__name__)

# Statuses that use up an opening. Stop alerting once these reach `openings`.
FILLING_STATUSES = ("hired", "completed")

# README_A section 2.7, verbatim (tested against the schema).
MATCH_WORKERS_FOR_JOB = text("""
SELECT w.id AS worker_id,
       round((ST_Distance(wp.geo, jp.geo)/1000)::numeric, 1) AS distance_km
FROM jobs j
JOIN pincodes jp ON jp.pincode = j.pincode
JOIN workers  w  ON w.status = 'active' AND w.is_adult
                AND j.category = ANY(w.categories)
                AND j.daily_wage >= w.min_daily_wage
JOIN pincodes wp ON wp.pincode = w.pincode
                AND ST_DWithin(wp.geo, jp.geo, w.max_km * 1000)
WHERE j.id = :job_id AND j.status = 'published'
  AND (j.apply_by IS NULL OR j.apply_by >= (now() AT TIME ZONE 'Asia/Kolkata')::date)
  AND NOT EXISTS (SELECT 1 FROM job_alerts a WHERE a.job_id = j.id AND a.worker_id = w.id)
ORDER BY distance_km
LIMIT 50;
""")

# Same criteria, from the worker's side. `skip_alerted` is False for the voice menu, which shows every open match.
_JOBS_FOR_WORKER = """
SELECT j.id AS job_id,
       round((ST_Distance(wp.geo, jp.geo)/1000)::numeric, 1) AS distance_km
FROM workers w
JOIN pincodes wp ON wp.pincode = w.pincode
JOIN jobs j ON j.status = 'published'
           AND (j.apply_by IS NULL OR j.apply_by >= (now() AT TIME ZONE 'Asia/Kolkata')::date)
           AND j.category = ANY(w.categories)
           AND j.daily_wage >= w.min_daily_wage
JOIN pincodes jp ON jp.pincode = j.pincode AND ST_DWithin(wp.geo, jp.geo, w.max_km * 1000)
WHERE w.id = :worker_id AND w.status = 'active' AND w.is_adult
  AND (SELECT count(*) FROM applications ap WHERE ap.job_id = j.id AND ap.status IN ('hired','completed')) < j.openings
  AND NOT EXISTS (SELECT 1 FROM applications ap WHERE ap.job_id = j.id AND ap.worker_id = w.id)
  {skip_alerted}
ORDER BY distance_km, j.published_at DESC NULLS LAST
LIMIT :limit
"""
_SKIP_ALERTED = "AND NOT EXISTS (SELECT 1 FROM job_alerts a WHERE a.job_id = j.id AND a.worker_id = w.id)"


def openings_left(db: Session, job: Job) -> int:
    n = db.execute(text("SELECT count(*) FROM applications WHERE job_id = :j AND status IN ('hired','completed')"),
                   {"j": job.id}).scalar_one()
    return job.openings - n


def match_reason(km, category: str, wage: int, asked: int) -> str:
    """Plain sentence, e.g. '5.5 km away, construction work, pays ₹500 (you asked ₹300+)'."""
    asked_part = f" (you asked ₹{asked}+)" if asked else ""
    return f"{float(km):.1f} km away, {category} work, pays ₹{wage}{asked_part}"


def place_name(db: Session, job: Job) -> str:
    """The locality the employer picked, or the PIN code's best-known one."""
    return job.place or db.get(Pincode, job.pincode).village


def _send_alert(db: Session, worker: Worker, job: Job, village: str, km) -> bool:
    """Record the alert and send the SMS in one savepoint; if either fails neither is kept, so it can be retried."""
    try:
        with db.begin_nested():
            db.add(JobAlert(job_id=job.id, worker_id=worker.id, distance_km=km,
                            match_reason=match_reason(km, job.category, job.daily_wage, worker.min_daily_wage)))
            db.flush()
            sms.send_sms(db, worker.phone, "job_alert", worker.language,
                         {"job_code": job.job_code, "title": job.title, "wage": job.daily_wage,
                          "hours": float(job.hours_per_day), "days": job.days_per_week, "village": village,
                          "km": float(km), "trust": db.get(Employer, job.employer_id).trust_score,
                          "pay_unit": job.pay_unit, "monthly_salary": job.monthly_salary,
                          "job_length": job.job_length, "training_given": job.training_given,
                          "pay": pay.pay_text(job.pay_unit, job.daily_wage, job.monthly_salary)},
                         job_id=job.id)
            log_event(db, "matching", "alert_sent", {"distance_km": float(km)}, job_id=job.id, worker_id=worker.id)
        return True
    except Exception:
        log.exception("Could not alert worker %s about job %s", worker.id, job.id)
        return False


def alert_job(db: Session, job_id: int) -> int:
    """Alert matching workers (up to 50) about a published job. Returns the number alerted. Commits."""
    job = db.get(Job, job_id)
    if job is None or job.status != "published":
        return 0
    if openings_left(db, job) <= 0:
        log_event(db, "matching", "alerting_stopped_openings_filled", {}, job_id=job.id)
        db.commit()
        return 0
    village = place_name(db, job)
    sent = 0
    for row in db.execute(MATCH_WORKERS_FOR_JOB, {"job_id": job.id}).mappings().all():
        if _send_alert(db, db.get(Worker, row["worker_id"]), job, village, row["distance_km"]):
            sent += 1
    log_event(db, "matching", "job_matched", {"alerts_sent": sent}, job_id=job.id)
    db.commit()
    return sent


def alert_worker(db: Session, worker_id: int) -> int:
    """After registration: alert the worker about up to 3 open matching jobs. Returns alerts sent. Commits."""
    worker = db.get(Worker, worker_id)
    if worker is None:
        return 0
    sent = 0
    rows = db.execute(text(_JOBS_FOR_WORKER.format(skip_alerted=_SKIP_ALERTED)),
                      {"worker_id": worker_id, "limit": 3}).mappings().all()
    for row in rows:
        job = db.get(Job, row["job_id"])
        if _send_alert(db, worker, job, place_name(db, job), row["distance_km"]):
            sent += 1
    log_event(db, "matching", "worker_matched", {"alerts_sent": sent}, worker_id=worker_id)
    db.commit()
    return sent


def jobs_for_worker(db: Session, worker_id: int, limit: int = 3) -> list[dict]:
    """Voice menu 'jobs near me': open matching jobs, nearest first. Read-only."""
    rows = db.execute(text(_JOBS_FOR_WORKER.format(skip_alerted="")), {"worker_id": worker_id, "limit": limit}).mappings().all()
    out = []
    for row in rows:
        job = db.get(Job, row["job_id"])
        out.append({"job_id": job.id, "job_code": job.job_code, "title": job.title, "category": job.category,
                    "daily_wage": job.daily_wage, "hours_per_day": float(job.hours_per_day),
                    "days_per_week": job.days_per_week, "village": place_name(db, job),
                    "distance_km": float(row["distance_km"]),
                    "trust_score": db.get(Employer, job.employer_id).trust_score,
                    "pay_unit": job.pay_unit, "monthly_salary": job.monthly_salary, "job_length": job.job_length,
                    "training_given": job.training_given, "payment_method": job.payment_method,
                    "apply_by": job.apply_by.isoformat() if job.apply_by else None})
    return out
