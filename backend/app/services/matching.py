"""Matching agent: finds workers for a published job (and jobs for a worker), records alerts, sends the SMS.

Matching uses only distance, work type, expected wage and the 18+ flag. No gender, caste or religion is ever collected.
Functions that alert (alert_job, alert_worker) commit their own work: each is a complete unit of action.
"""
import logging
from datetime import date, timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.events import log_event
from app.models import Application, Employer, Job, JobAlert, Pincode, Worker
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


# ---------------------------------------------------------------- trust, in words a worker understands
def trust_words(score: int, lang: str) -> str:
    """Workers see words, not a number: 85+ very trusted, 70-84 trusted, below 70 (new or a complaint
    under review) still being checked. Below 60 an employer cannot post at all."""
    hindi = lang != "en-IN"
    if score >= 85:
        return "बहुत भरोसेमंद मालिक" if hindi else "Very trusted employer"
    if score >= 70:
        return "भरोसेमंद मालिक" if hindi else "Trusted employer"
    return "मालिक की जाँच जारी" if hindi else "Employer being checked"


def pay_words(job: Job, lang: str) -> str:
    """'25000 रुपये महीना' / 'Rs 450 a day': pay as the employer offered it, in the worker's words."""
    monthly = job.pay_unit == "month" and job.monthly_salary
    if lang != "en-IN":
        return f"{job.monthly_salary} रुपये महीना" if monthly else f"{job.daily_wage} रुपये रोज़"
    return f"Rs {job.monthly_salary} a month" if monthly else f"Rs {job.daily_wage} a day"


def trust_sentence(score: int, lang: str) -> str:
    return f" {trust_words(score, lang)}" + ("." if lang == "en-IN" else "।")


# ---------------------------------------------------------------- jobs on the same days
# A job without an end date runs for this long, for deciding whether two jobs clash.
OPEN_ENDED_DAYS = {"short": 7, "seasonal": 90, "long_term": 3650}
MAX_CHOICES = 3          # at most this many jobs in one "pick one" SMS


def job_span(job: Job) -> tuple[date, date]:
    """The days a job takes: start to end date, or an estimate from its length when there is no end date."""
    end = job.end_date or (job.start_date + timedelta(days=OPEN_ENDED_DAYS.get(job.job_length or "short", 7) - 1))
    return job.start_date, end


def jobs_clash(a: Job, b: Job) -> bool:
    (a0, a1), (b0, b1) = job_span(a), job_span(b)
    return a0 <= b1 and b0 <= a1


def _parse_date(val) -> date | None:
    if isinstance(val, date):
        return val
    if isinstance(val, str) and val.strip():
        try:
            return date.fromisoformat(val.strip()[:10])
        except ValueError:
            return None
    return None


def _span_any(job_or_dict) -> tuple[date, date] | None:
    if isinstance(job_or_dict, dict):
        sd = _parse_date(job_or_dict.get("start_date"))
        if sd is None:
            return None
        ed = _parse_date(job_or_dict.get("end_date"))
        jl = str(job_or_dict.get("job_length") or "short")
        return sd, (ed or (sd + timedelta(days=OPEN_ENDED_DAYS.get(jl, 7) - 1)))
    if not getattr(job_or_dict, "start_date", None):
        return None
    return job_span(job_or_dict)


def active_hired_jobs(db: Session, worker: Worker) -> list[dict]:
    """Return all currently `hired` jobs for `worker` across local DB and Supabase."""
    from app.services import supabase_sync

    out: list[dict] = []
    seen_codes: set[str] = set()
    rows = db.scalars(
        select(Job)
        .join(Application, Application.job_id == Job.id)
        .where(Application.worker_id == worker.id, Application.status == "hired")
        .order_by(Application.id.desc())
    ).all()
    for h in rows:
        code = str(h.job_code or "")
        if code:
            seen_codes.add(code)
        out.append(
            {
                "id": h.id,
                "job_code": code,
                "title": h.title,
                "start_date": h.start_date,
                "end_date": h.end_date,
                "job_length": getattr(h, "job_length", "short"),
            }
        )
    for sj in supabase_sync.fetch_hired_jobs(worker.phone):
        code = str(sj.get("job_code") or "")
        if code and code in seen_codes:
            continue
        if code:
            seen_codes.add(code)
        out.append(sj)
    return out


def hired_conflict(
    db: Session,
    worker: Worker,
    target_job=None,
    *,
    cached_hired: list[dict] | None = None,
) -> dict | None:
    """Return the active hired job dict if `worker` is already hired (overall or clashing with `target_job`)."""
    hired_list = cached_hired if cached_hired is not None else active_hired_jobs(db, worker)
    if not hired_list:
        return None
    if target_job is None:
        h0 = hired_list[0]
        return {"job_code": str(h0.get("job_code") or ""), "title": str(h0.get("title") or "Job")}
    t_code = str(target_job.get("job_code") if isinstance(target_job, dict) else getattr(target_job, "job_code", "") or "")
    t_span = _span_any(target_job)
    for h in hired_list:
        h_code = str(h.get("job_code") or "")
        if t_code and h_code and t_code == h_code:
            continue
        h_span = _span_any(h)
        if t_span is None or h_span is None:
            return {"job_code": h_code, "title": str(h.get("title") or "Job")}
        (a0, a1), (b0, b1) = h_span, t_span
        if a0 <= b1 and b0 <= a1:
            return {"job_code": h_code, "title": str(h.get("title") or "Job")}
    return None


def busy_on(db: Session, worker: Worker, job: Job) -> bool:
    """The worker is hired (and still working) on another job on some of the same days."""
    hired = db.scalars(select(Job).join(Application, Application.job_id == Job.id)
                       .where(Application.worker_id == worker.id, Application.status == "hired", Job.id != job.id)).all()
    return any(jobs_clash(h, job) for h in hired)


def open_clashing_alerts(db: Session, worker: Worker, job: Job) -> list[tuple[Job, float]]:
    """Other jobs this worker was alerted to, has not answered yet, can still apply to, and that fall on the same days."""
    rows = db.execute(select(Job, JobAlert.distance_km).join(JobAlert, JobAlert.job_id == Job.id)
                      .where(JobAlert.worker_id == worker.id, JobAlert.response.is_(None), Job.id != job.id,
                             Job.status == "published")
                      .order_by(JobAlert.id.desc())).all()
    today = _today_ist()
    out = [(j, float(km)) for j, km in rows
           if (j.apply_by is None or j.apply_by >= today) and jobs_clash(j, job)
           and not db.scalar(select(Application.id).where(Application.job_id == j.id, Application.worker_id == worker.id))]
    return out[: MAX_CHOICES - 1]


def _today_ist() -> date:
    from datetime import datetime, timezone
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


def _duration(job: Job, hindi: bool) -> str:
    if job.job_length == "long_term":
        return "लंबे समय का" if hindi else "long-term"
    days = (job_span(job)[1] - job.start_date).days + 1
    if job.end_date is None and job.job_length == "seasonal":
        return "मौसमी" if hindi else "seasonal"
    return f"{days} दिन" if hindi else (f"{days} day" if days == 1 else f"{days} days")


def choice_lines(db: Session, choices: list[tuple[Job, float]], lang: str) -> str:
    """One short line per job: what, where, how far, pay, how long, code. The worker compares and picks."""
    hindi = lang != "en-IN"
    lines = []
    for n, (j, km) in enumerate(choices, 1):
        pay_part = pay.pay_text(j.pay_unit, j.daily_wage, j.monthly_salary)
        if hindi:
            pay_part = pay_part.replace("Rs ", "₹").replace("/day", "/दिन").replace("/month", "/महीना")
        code = f"कोड {j.job_code}" if hindi else f"code {j.job_code}"
        lines.append(f"{n}) {j.title}, {place_name(db, j)} {float(km):.0f} km, {pay_part}, {_duration(j, hindi)}, {code}")
    return "\n".join(lines)


def _send_alert(db: Session, worker: Worker, job: Job, village: str, km, clashing: list[tuple[Job, float]] | None = None,
                record_too: bool = False) -> bool:
    """Record the alert and send the SMS in one savepoint; if either fails neither is kept, so it can be retried.

    If the worker already has unanswered alerts for jobs on the same days, one "pick one" SMS lists them all
    side by side (place, distance, pay, how long, code) instead of another separate alert.
    record_too: the clashing jobs are new for this worker too (registration), so their alerts are recorded here."""
    try:
        with db.begin_nested():
            db.add(JobAlert(job_id=job.id, worker_id=worker.id, distance_km=km,
                            match_reason=match_reason(km, job.category, job.daily_wage, worker.min_daily_wage)))
            for j, k in (clashing or []) if record_too else []:
                db.add(JobAlert(job_id=j.id, worker_id=worker.id, distance_km=k,
                                match_reason=match_reason(k, j.category, j.daily_wage, worker.min_daily_wage)))
            db.flush()
            if clashing:
                choices = [(job, float(km)), *clashing]
                sms.send_sms(db, worker.phone, "job_choice", worker.language,
                             {"count": len(choices), "lines": choice_lines(db, choices, worker.language),
                              "codes": ", ".join(j.job_code for j, _ in choices),
                              "first_code": choices[0][0].job_code}, job_id=job.id)
                log_event(db, "matching", "alert_sent_as_choice", {"distance_km": float(km), "with_jobs": [j.id for j, _ in clashing]},
                          job_id=job.id, worker_id=worker.id)
                return True
            sms.send_sms(db, worker.phone, "job_alert", worker.language,
                         {"job_code": job.job_code, "title": job.title, "wage": job.daily_wage,
                          "hours": f"{float(job.hours_per_day):g}", "days": job.days_per_week, "village": village,
                          "km": f"{round(float(km), 1):g}", "trust": db.get(Employer, job.employer_id).trust_score,
                          "trust_note": trust_sentence(db.get(Employer, job.employer_id).trust_score, worker.language),
                          "pay_unit": job.pay_unit, "monthly_salary": job.monthly_salary,
                          "job_length": job.job_length, "training_given": job.training_given,
                          "pay": pay_words(job, worker.language)},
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
        worker = db.get(Worker, row["worker_id"])
        if busy_on(db, worker, job):            # already hired somewhere on those days
            log_event(db, "matching", "skipped_busy", {}, job_id=job.id, worker_id=worker.id)
            continue
        if _send_alert(db, worker, job, village, row["distance_km"], open_clashing_alerts(db, worker, job)):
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
    # Jobs on the same days go into one "pick one" SMS; others get their own alert.
    pending: list[tuple[Job, float]] = []
    for row in rows:
        job = db.get(Job, row["job_id"])
        if not busy_on(db, worker, job):
            pending.append((job, float(row["distance_km"])))
    while pending:
        job, km = pending.pop(0)
        together = [(j, k) for j, k in pending if jobs_clash(job, j)][: MAX_CHOICES - 1]
        pending = [p for p in pending if p not in together]
        if together:
            ok = _send_alert(db, worker, job, place_name(db, job), km, together, record_too=True)
        else:                                   # alone among the new ones: compare with earlier unanswered alerts
            ok = _send_alert(db, worker, job, place_name(db, job), km, open_clashing_alerts(db, worker, job))
        if ok:
            sent += 1 + len(together)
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
                    "trust_words": trust_words(db.get(Employer, job.employer_id).trust_score, "hi-IN"),
                    "pay_unit": job.pay_unit, "monthly_salary": job.monthly_salary, "job_length": job.job_length,
                    "training_given": job.training_given, "payment_method": job.payment_method,
                    "apply_by": job.apply_by.isoformat() if job.apply_by else None})
    return out
