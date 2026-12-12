import random
import re
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import ApiError, current_employer
from app.core.db import get_db
from app.core.events import log_event
from app.models import Application, Employer, Job, JobAlert, Pincode
from app.routers.employer.ratelimit import submit_limiter
from app.routers.employer.sms_preview import render_job_alert_preview
from app.services import applications as app_svc
from app.services import complaints, pincode_places
from app.services.pay import JOB_LENGTHS, PAY_UNITS, PAYMENT_METHODS, per_day
from app.services.listing_check import check_job
from app.services.matching import alert_job

router = APIRouter()
pincode_places.warm_up()

CATEGORIES = ["farm", "construction", "factory", "shop", "delivery", "driving", "electrical", "plumbing",
              "tailoring", "domestic", "other"]
PAY_CYCLES = ["daily", "weekly", "monthly"]
BENEFITS = ["food", "stay", "transport"]
EDITABLE = {"category", "title", "description", "openings", "daily_wage", "pay_cycle", "hours_per_day",
            "days_per_week", "start_date", "end_date", "apply_by", "pincode", "place", "benefits",
            "pay_unit", "monthly_salary", "job_length", "payment_method", "training_given", "pf_esi"}
# daily_wage or monthly_salary is required depending on pay_unit (see finalize_job).
REQUIRED = EDITABLE - {"end_date", "benefits", "place", "daily_wage", "monthly_salary", "pay_unit", "job_length",
                       "payment_method", "training_given", "pf_esi"}
IST = timezone(timedelta(hours=5, minutes=30))


def today_ist() -> date:
    return datetime.now(IST).date()


def _err(msg: str):
    return ApiError("VALIDATION", msg, 422)


def _int(data: dict, key: str, label: str, lo: int, hi: int | None = None) -> int:
    v = data[key]
    if isinstance(v, bool) or not isinstance(v, (int, str, float)):
        raise _err(f"{label} must be a whole number.")
    try:
        f = float(v)
    except ValueError:
        raise _err(f"{label} must be a whole number.")
    if f != int(f):
        raise _err(f"{label} must be a whole number.")
    n = int(f)
    if n < lo or (hi is not None and n > hi):
        raise _err(f"{label} must be between {lo} and {hi}." if hi is not None else f"{label} must be at least {lo}.")
    return n


def _date(data: dict, key: str, label: str) -> date:
    try:
        return date.fromisoformat(str(data[key]))
    except ValueError:
        raise _err(f"{label} must be a valid date (YYYY-MM-DD).")


def clean_job_fields(db: Session, data: dict, partial: bool) -> dict:
    """Validate and normalise job input. Unknown keys are ignored, so clients cannot set status or risk_score."""
    data = {k: v for k, v in data.items() if k in EDITABLE}
    if not partial:
        missing = [k for k in REQUIRED if data.get(k) in (None, "")]
        if missing:
            raise _err("Missing required fields: " + ", ".join(sorted(missing)) + ".")
    out: dict = {}
    if "category" in data:
        if data["category"] not in CATEGORIES:
            raise _err("Choose a valid type of work.")
        out["category"] = data["category"]
    if "title" in data:
        t = str(data["title"]).strip()
        if not 3 <= len(t) <= 80:
            raise _err("Job title must be 3 to 80 characters.")
        out["title"] = t
    if "description" in data:
        d = str(data["description"]).strip()
        if not 10 <= len(d) <= 1000:
            raise _err("Description must be 10 to 1000 characters.")
        out["description"] = d
    if "openings" in data:
        out["openings"] = _int(data, "openings", "Openings", 1, 500)
    if data.get("daily_wage") not in (None, ""):            # empty for monthly jobs: worked out from the salary
        out["daily_wage"] = _int(data, "daily_wage", "Daily wage", 1, 100000)
    if "pay_cycle" in data:
        if data["pay_cycle"] not in PAY_CYCLES:
            raise _err("Choose how often workers are paid.")
        out["pay_cycle"] = data["pay_cycle"]
    if "hours_per_day" in data:
        try:
            h = round(float(data["hours_per_day"]), 1)
        except (TypeError, ValueError):
            raise _err("Hours per day must be a number.")
        if not 0 < h <= 12:
            raise _err("Hours per day must be more than 0 and at most 12.")
        out["hours_per_day"] = h
    if "days_per_week" in data:
        out["days_per_week"] = _int(data, "days_per_week", "Days per week", 1, 6)
    if "start_date" in data:
        sd = _date(data, "start_date", "Start date")
        if sd < date.today() - timedelta(days=1):  # one day of slack for timezones
            raise _err("Start date cannot be in the past.")
        out["start_date"] = sd
    if "end_date" in data:
        out["end_date"] = _date(data, "end_date", "End date") if data["end_date"] not in (None, "") else None
    if "apply_by" in data:
        ab = _date(data, "apply_by", "Last day to apply")
        if ab < today_ist():
            raise _err("The last day to apply cannot be in the past.")
        out["apply_by"] = ab
    if "place" in data:
        out["place"] = str(data["place"]).strip()[:80] or None
    if "pay_unit" in data:
        if data["pay_unit"] not in PAY_UNITS:
            raise _err("Pay must be per day or per month.")
        out["pay_unit"] = data["pay_unit"]
    if "monthly_salary" in data:
        out["monthly_salary"] = (_int(data, "monthly_salary", "Monthly salary", 1000, 1000000)
                                 if data["monthly_salary"] not in (None, "") else None)
    if "job_length" in data:
        if data["job_length"] not in JOB_LENGTHS:
            raise _err("Choose how long the job lasts.")
        out["job_length"] = data["job_length"]
    if "payment_method" in data:
        if data["payment_method"] not in (*PAYMENT_METHODS, None, ""):
            raise _err("Payment can be by cash, UPI or bank transfer.")
        out["payment_method"] = data["payment_method"] or None
    for flag in ("training_given", "pf_esi"):
        if flag in data:
            out[flag] = data[flag] is True
    if "benefits" in data:
        b = data["benefits"]
        if not isinstance(b, list) or any(x not in BENEFITS for x in b):
            raise _err("Benefits can only be food, stay or transport.")
        out["benefits"] = sorted(set(b))
    if "pincode" in data:
        pin = str(data["pincode"]).strip()
        if not re.fullmatch(r"\d{6}", pin) or not pincode_places.ensure_pincode(db, pin):
            raise _err("Choose a work location from the PIN list.")
        out["pincode"] = pin
    return out


def finalize_job(job: Job) -> None:
    """Fill the fields that follow from others, then check the whole job. Raises VALIDATION."""
    job.pay_unit = job.pay_unit or "day"
    job.job_length = job.job_length or "short"
    if job.pay_unit == "month":
        if not job.monthly_salary:
            raise _err("Enter the monthly salary.")
        job.daily_wage = per_day(job.monthly_salary, job.days_per_week)
        job.pay_cycle = "monthly"
    else:
        if not job.daily_wage:
            raise _err("Missing required fields: daily_wage.")
        job.monthly_salary = None
    if job.job_length == "long_term":
        job.end_date = None                    # a long-term job has no end date
    job.training_given, job.pf_esi = bool(job.training_given), bool(job.pf_esi)
    check_dates(job.start_date, job.end_date, job.apply_by)


def check_dates(start: date, end: date | None, apply_by: date | None) -> None:
    if end and end < start:
        raise _err("End date cannot be before the start date.")
    if apply_by and apply_by >= start:
        raise _err("The last day to apply must be before the start date.")


def applications_open(j: Job) -> bool:
    """Workers can apply until the end of the last day to apply (India time). Screening and hiring go on after it."""
    return j.status == "published" and (j.apply_by is None or j.apply_by >= today_ist())


def _extras(db: Session, jobs: list[Job]) -> tuple[dict, dict, dict]:
    """Location, alert count and funnel for many jobs in three queries (not four per job)."""
    ids = [j.id for j in jobs]
    pins = {r["pincode"]: r for r in db.execute(text(
        "SELECT pincode, village, district, state, ST_Y(geo::geometry) AS lat, ST_X(geo::geometry) AS lng "
        "FROM pincodes WHERE pincode = ANY(:p)"), {"p": list({j.pincode for j in jobs})}).mappings()}
    alerts = dict(db.execute(select(JobAlert.job_id, func.count()).where(JobAlert.job_id.in_(ids))
                             .group_by(JobAlert.job_id)).all()) if ids else {}
    funnel = {r[0]: r[1:] for r in db.execute(
        select(Application.job_id, func.count(Application.id), func.count(Application.screening_at),
               func.count(Application.hired_at)).where(Application.job_id.in_(ids)).group_by(Application.job_id)).all()} if ids else {}
    return pins, alerts, funnel


def job_out(db: Session, j: Job, extras: tuple[dict, dict, dict] | None = None, trust: int | None = None) -> dict:
    pins, alerts, funnel = extras or _extras(db, [j])
    pin = pins[j.pincode]
    a = alerts.get(j.id, 0)
    f = funnel.get(j.id, (0, 0, 0))
    place = j.place or pin["village"]
    return {
        "id": j.id, "job_code": j.job_code, "title": j.title, "category": j.category, "description": j.description,
        "daily_wage": j.daily_wage, "pay_cycle": j.pay_cycle, "hours_per_day": float(j.hours_per_day),
        "days_per_week": j.days_per_week, "start_date": j.start_date.isoformat(),
        "end_date": j.end_date.isoformat() if j.end_date else None,
        "apply_by": j.apply_by.isoformat() if j.apply_by else None, "applications_open": applications_open(j),
        "openings": j.openings, "pincode": j.pincode, "place": place,
        "village": place, "district": pin["district"], "state": pin["state"],
        "lat": pin["lat"], "lng": pin["lng"], "benefits": j.benefits, "status": j.status,
        "risk_score": j.risk_score, "risk_reasons": j.risk_reasons, "created_at": j.created_at.isoformat(),
        "published_at": j.published_at.isoformat() if j.published_at else None,
        "alerts_sent": a,
        "funnel": {"alerts": a, "applied": f[0], "screening": f[1], "hired": f[2]},
        "pay_unit": j.pay_unit, "monthly_salary": j.monthly_salary, "job_length": j.job_length,
        "payment_method": j.payment_method, "training_given": j.training_given, "pf_esi": j.pf_esi,
        "sms_preview": render_job_alert_preview(j.job_code, j, place, trust),
    }


def _trust_gate(emp: Employer) -> None:
    if emp.role != "admin" and emp.trust_score < complaints.POST_MIN_TRUST:
        raise ApiError("TRUST_TOO_LOW", f"Your trust score is {emp.trust_score}. You can post jobs again when it is "
                                        f"{complaints.POST_MIN_TRUST} or more.", 403)


def own_job(db: Session, emp: Employer, job_id: int) -> Job:
    """Every employer query filters by the logged-in employer's id. Someone else's job looks like 'not found'."""
    j = db.scalar(select(Job).where(Job.id == job_id, Job.employer_id == emp.id))
    if j is None:
        raise ApiError("JOB_NOT_FOUND", "Job not found.", 404)
    return j


@router.get("/pincodes")
def search_pincodes(q: str = Query(default="", max_length=60), db: Session = Depends(get_db),
                    _: Employer = Depends(current_employer)):
    """Any Indian PIN code or locality: "110030" or "Mehrauli". One row per locality."""
    return pincode_places.search(db, q)


@router.post("/jobs/sms-preview")
def sms_preview(body: dict = Body(...), db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    """Preview before saving. The real job code is assigned on save, so a placeholder is shown here."""
    f = clean_job_fields(db, body, partial=False)
    job = Job(**f)
    finalize_job(job)
    village = f.get("place") or db.get(Pincode, f["pincode"]).village
    return {"sms_preview": render_job_alert_preview("0000", job, village, emp.trust_score),
            "job_code_note": "The real 4-digit job code is assigned when you save."}


@router.post("/jobs")
def create_job(body: dict = Body(...), db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    if emp.verification == "suspended":
        raise ApiError("EMPLOYER_SUSPENDED", "Your account is suspended and cannot post jobs.", 403)
    _trust_gate(emp)
    f = clean_job_fields(db, body, partial=False)
    finalize_job(Job(**f))                     # validate before trying codes
    for _ in range(20):
        job = Job(employer_id=emp.id, job_code=f"{random.randint(1000, 9999)}", status="draft", **f)
        finalize_job(job)
        db.add(job)
        try:
            db.commit()
            return job_out(db, job, trust=emp.trust_score)
        except IntegrityError:  # job_code collision: try another code
            db.rollback()
    raise ApiError("CODE_EXHAUSTED", "Could not assign a job code. Please try again.", 503)


@router.get("/jobs")
def list_jobs(status: str | None = None, db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    stmt = select(Job).where(Job.employer_id == emp.id).order_by(Job.created_at.desc(), Job.id.desc())
    if status:
        stmt = stmt.where(Job.status == status)
    jobs = list(db.scalars(stmt))
    extras = _extras(db, jobs)
    return [job_out(db, j, extras, emp.trust_score) for j in jobs]


@router.get("/jobs/{job_id}")
def get_job(job_id: int, db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    return job_out(db, own_job(db, emp, job_id), trust=emp.trust_score)


@router.patch("/jobs/{job_id}")
def patch_job(job_id: int, body: dict = Body(...), db: Session = Depends(get_db),
              emp: Employer = Depends(current_employer)):
    job = own_job(db, emp, job_id)
    if job.status != "draft":
        raise ApiError("JOB_NOT_EDITABLE", "Only draft jobs can be edited.", 409)
    for k, v in clean_job_fields(db, body, partial=True).items():
        setattr(job, k, v)
    try:
        finalize_job(job)
    except ApiError:
        db.rollback()
        raise
    db.commit()
    return job_out(db, job, trust=emp.trust_score)


@router.post("/jobs/{job_id}/submit", dependencies=[Depends(submit_limiter)])
def submit_job(job_id: int, db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    """Listing check, then publish and match / send to admin review / reject."""
    job = own_job(db, emp, job_id)
    if job.status != "draft":
        raise ApiError("JOB_NOT_DRAFT", "Only a draft job can be submitted.", 409)
    if emp.verification == "suspended":
        raise ApiError("EMPLOYER_SUSPENDED", "Your account is suspended and cannot post jobs.", 403)
    _trust_gate(emp)
    if job.apply_by and job.apply_by < today_ist():
        raise ApiError("APPLY_BY_PASSED", "The last day to apply has passed. Choose a later date first.", 409)
    result = check_job(db, job, emp)
    job.risk_score, job.risk_reasons = result.score, result.reasons
    job.status = {"publish": "published", "review": "in_review", "reject": "rejected"}[result.decision]
    if job.status == "published":
        job.published_at = datetime.now(timezone.utc)
    db.commit()
    alerts = alert_job(db, job.id) if job.status == "published" else 0
    return {"status": job.status, "risk_score": job.risk_score, "risk_reasons": job.risk_reasons,
            "alerts_sent": alerts, "job": job_out(db, job, trust=emp.trust_score)}


@router.post("/jobs/{job_id}/close")
def close_job(job_id: int, db: Session = Depends(get_db), emp: Employer = Depends(current_employer)):
    """Stop the job. Workers still waiting (applied or invited) are told by SMS; hired workers are not affected."""
    job = own_job(db, emp, job_id)
    if job.status != "published":
        raise ApiError("JOB_NOT_OPEN", "Only a published job can be closed.", 409)
    job.status = "closed"
    log_event(db, "matching", "job_closed", {"by_employer": emp.id}, job_id=job.id)
    db.commit()
    waiting = db.scalars(select(Application).where(Application.job_id == job.id,
                                                   Application.status.in_(("applied", "screening")))).all()
    for application in waiting:
        app_svc.reject(db, application, job)          # sends the "rejected" SMS
    return {**job_out(db, job, trust=emp.trust_score), "applicants_notified": len(waiting)}
