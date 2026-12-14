"""Supabase REST API integration for reading published jobs and pushing worker profiles."""
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Message, Worker

load_dotenv(Path(__file__).resolve().parents[3] / ".env", override=False)

log = logging.getLogger(__name__)


def _config() -> tuple[str, str]:
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_KEY") or "").strip()
    return url, key


def _headers(key: str, *, prefer: str | None = None) -> dict[str, str]:
    h = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    if prefer:
        h["Prefer"] = prefer
    return h


def fetch_published_jobs(
    categories: list[str] | None = None,
    min_wage: int = 0,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Fetch published jobs from Supabase `/rest/v1/jobs`."""
    url, key = _config()
    if not url or not key:
        return []
    try:
        params: dict[str, str] = {
            "status": "eq.published",
            "openings": "gt.0",
            "select": "*",
            "order": "daily_wage.desc",
            "limit": str(limit),
        }
        if categories:
            params["category"] = f"in.({','.join(categories)})"
        if min_wage > 0:
            params["daily_wage"] = f"gte.{int(min_wage)}"
        resp = httpx.get(
            f"{url}/rest/v1/jobs",
            headers=_headers(key),
            params=params,
            timeout=10.0,
        )
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list):
            return []
        cats = set(categories or [])
        return [
            r
            for r in rows
            if (not cats or r.get("category") in cats) and int(r.get("daily_wage") or 0) >= min_wage
        ]
    except Exception as exc:
        log.warning("Supabase fetch_published_jobs failed: %s", exc)
        return []


def find_job_by_code(job_code: str) -> dict[str, Any] | None:
    """Look up a job by 4-digit job_code in Supabase `/rest/v1/jobs`."""
    url, key = _config()
    if not url or not key or not job_code:
        return None
    try:
        resp = httpx.get(
            f"{url}/rest/v1/jobs",
            headers=_headers(key),
            params={"job_code": f"eq.{job_code}", "select": "*", "limit": "1"},
            timeout=10.0,
        )
        resp.raise_for_status()
        rows = resp.json()
        if isinstance(rows, list) and rows:
            return rows[0]
        return None
    except Exception as exc:
        log.warning("Supabase find_job_by_code failed: %s", exc)
        return None


def push_worker(worker: Worker) -> bool:
    """Upsert a worker profile to Supabase `/rest/v1/workers` by phone."""
    url, key = _config()
    if not url or not key:
        return False

    payload = {
        "phone": worker.phone,
        "name": worker.name,
        "address_text": worker.address_text,
        "pincode": worker.pincode,
        "language": worker.language,
        "categories": worker.categories or [],
        "max_km": worker.max_km if worker.max_km is not None else 10,
        "min_daily_wage": worker.min_daily_wage if worker.min_daily_wage is not None else 0,
        "is_adult": bool(worker.is_adult),
        "safety_word": worker.safety_word,
        "iti_verified": bool(worker.iti_verified),
        "status": worker.status,
    }
    try:
        resp = httpx.post(
            f"{url}/rest/v1/workers",
            headers=_headers(key, prefer="resolution=merge-duplicates,return=minimal"),
            params={"on_conflict": "phone"},
            json=payload,
            timeout=10.0,
        )
        if resp.status_code >= 400:
            log.warning("Supabase push_worker HTTP %s: %s", resp.status_code, resp.text)
            return False
        return True
    except Exception as exc:
        log.warning("Supabase push_worker failed: %s", exc)
        return False


def decrement_job_openings(job_code: str, new_openings: int | None = None) -> bool:
    """Decrement remaining openings for a job in Supabase `/rest/v1/jobs`."""
    url, key = _config()
    if not url or not key or not job_code:
        return False
    try:
        target = new_openings
        if target is None:
            row = find_job_by_code(job_code)
            if not row:
                return False
            cur = int(row.get("openings") or 0)
            if cur <= 0:
                return False
            target = cur - 1
        body = {"status": "closed"} if int(target) <= 0 else {"openings": int(target)}
        resp = httpx.patch(
            f"{url}/rest/v1/jobs",
            headers=_headers(key, prefer="return=minimal"),
            params={"job_code": f"eq.{job_code}"},
            json=body,
            timeout=10.0,
        )
        if resp.status_code >= 400:
            log.warning("Supabase decrement_job_openings HTTP %s: %s", resp.status_code, resp.text)
            return False
        return True
    except Exception as exc:
        log.warning("Supabase decrement_job_openings failed: %s", exc)
        return False


def _find_worker_id(url: str, key: str, phone: str) -> int | None:
    try:
        resp = httpx.get(
            f"{url}/rest/v1/workers",
            headers=_headers(key),
            params={"phone": f"eq.{phone}", "select": "id", "limit": "1"},
            timeout=10.0,
        )
        resp.raise_for_status()
        rows = resp.json()
        if isinstance(rows, list) and rows:
            return int(rows[0]["id"])
    except Exception as exc:
        log.warning("Supabase _find_worker_id failed: %s", exc)
    return None


def push_application(worker: Worker, job_code: str, channel: str = "call") -> bool:
    """Record consent + application in Supabase so the employer website sees the applicant."""
    url, key = _config()
    if not url or not key or not job_code:
        return False
    try:
        push_worker(worker)
        worker_id = _find_worker_id(url, key, worker.phone)
        job = find_job_by_code(job_code)
        if not worker_id or not job:
            return False
        job_id = int(job["id"])

        httpx.post(
            f"{url}/rest/v1/consent_log",
            headers=_headers(key, prefer="return=minimal"),
            json={
                "worker_id": worker_id,
                "job_id": job_id,
                "purpose": "share_with_employer",
                "channel": channel,
            },
            timeout=10.0,
        )
        resp = httpx.post(
            f"{url}/rest/v1/applications",
            headers=_headers(key, prefer="resolution=ignore-duplicates,return=minimal"),
            params={"on_conflict": "job_id,worker_id"},
            json={
                "job_id": job_id,
                "worker_id": worker_id,
                "status": "applied",
                "channel": channel,
            },
            timeout=10.0,
        )
        if resp.status_code >= 400:
            log.warning("Supabase push_application HTTP %s: %s", resp.status_code, resp.text)
            return False
        return True
    except Exception as exc:
        log.warning("Supabase push_application failed: %s", exc)
        return False


def fetch_worker_applications(phone: str, limit: int = 5) -> list[dict[str, Any]]:
    """Fetch worker's past job applications + approval status from Supabase."""
    url, key = _config()
    if not url or not key or not phone:
        return []
    try:
        wid = _find_worker_id(url, key, phone)
        if not wid:
            return []
        resp = httpx.get(
            f"{url}/rest/v1/applications",
            headers=_headers(key),
            params={
                "worker_id": f"eq.{wid}",
                "select": "id,job_id,status,jobs(job_code,title,employer_id)",
                "order": "id.desc",
                "limit": str(limit),
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        rows = resp.json()
        return rows if isinstance(rows, list) else []
    except Exception as exc:
        log.warning("Supabase fetch_worker_applications failed: %s", exc)
        return []


_EMP_NAME_CACHE: dict[int, str] = {}
_MSG_SYNC_LAST: dict[str, float] = {}


def get_employer_name(employer_id: int | None) -> str:
    """Resolve employer business_name from Supabase `/rest/v1/employers` with short in-memory cache."""
    if not employer_id:
        return "Kaam Line Employer"
    eid = int(employer_id)
    if eid in _EMP_NAME_CACHE:
        return _EMP_NAME_CACHE[eid]
    url, key = _config()
    if not url or not key or "PYTEST_CURRENT_TEST" in os.environ:
        return "Kaam Line Employer"
    try:
        resp = httpx.get(
            f"{url}/rest/v1/employers",
            headers=_headers(key),
            params={"id": f"eq.{eid}", "select": "business_name", "limit": "1"},
            timeout=2.5,
        )
        resp.raise_for_status()
        rows = resp.json()
        if isinstance(rows, list) and rows and rows[0].get("business_name"):
            name = str(rows[0]["business_name"]).strip()
            _EMP_NAME_CACHE[eid] = name
            return name
    except Exception as exc:
        log.warning("Supabase get_employer_name failed: %s", exc)
    return "Kaam Line Employer"


def sync_messages_for_phone(db: Session, phone: str, *, force: bool = False) -> int:
    """Pull outbound SMS for `phone` from Supabase `/rest/v1/messages` so employer-site updates arrive in phone-sim."""
    if "PYTEST_CURRENT_TEST" in os.environ and not force:
        return 0
    url, key = _config()
    if not url or not key or not phone:
        return 0
    now_mono = time.monotonic()
    last = _MSG_SYNC_LAST.get(phone, 0.0)
    if not force and (now_mono - last) < 2.5:
        return 0
    _MSG_SYNC_LAST[phone] = now_mono

    try:
        resp = httpx.get(
            f"{url}/rest/v1/messages",
            headers=_headers(key),
            params={
                "phone": f"eq.{phone}",
                "direction": "eq.out",
                "select": "id,sender,body,language,template,read_at,created_at",
                "order": "id.desc",
                "limit": "25",
            },
            timeout=2.0,
        )
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list) or not rows:
            return 0
    except Exception as exc:
        log.warning("Supabase sync_messages_for_phone failed: %s", exc)
        return 0

    existing_rows = db.execute(
        select(Message.template, Message.body).where(Message.phone == phone, Message.direction == "out")
    ).all()
    seen_pairs = {(str(t or ""), str(b or "").strip()) for t, b in existing_rows}

    inserted = 0
    for row in reversed(rows):
        body = str(row.get("body") or "").strip()
        if not body:
            continue
        tpl = row.get("template")
        key_pair = (str(tpl or ""), body)
        if key_pair in seen_pairs:
            continue
        seen_pairs.add(key_pair)
        created_at = datetime.now(timezone.utc)
        raw_ts = row.get("created_at")
        if raw_ts:
            try:
                created_at = datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00"))
            except ValueError:
                pass
        db.add(
            Message(
                phone=phone,
                direction="out",
                sender=str(row.get("sender") or "VM-KAAMLN-S"),
                body=body,
                language=str(row.get("language") or "hi-IN"),
                template=str(tpl) if tpl else None,
                read_at=None,
                created_at=created_at,
            )
        )
        inserted += 1
    if inserted:
        db.flush()
    return inserted


def respond_screening_in_supabase(phone: str, accept: bool) -> dict[str, Any] | None:
    """Handle `1`/`2` reply to a Supabase-synced screening invite."""
    url, key = _config()
    if not url or not key or not phone or "PYTEST_CURRENT_TEST" in os.environ:
        return None
    try:
        wid = _find_worker_id(url, key, phone)
        if not wid:
            return None
        resp = httpx.get(
            f"{url}/rest/v1/applications",
            headers=_headers(key),
            params={
                "worker_id": f"eq.{wid}",
                "status": "eq.screening",
                "select": "id,job_id,jobs(employer_id,place,pincode)",
                "order": "id.desc",
                "limit": "1",
            },
            timeout=3.0,
        )
        resp.raise_for_status()
        apps = resp.json()
        if not isinstance(apps, list) or not apps:
            return None
        app = apps[0]
        jinfo = app.get("jobs") or {}
        bname = get_employer_name(jinfo.get("employer_id"))
        if accept:
            httpx.post(
                f"{url}/rest/v1/consent_log",
                headers=_headers(key, prefer="return=minimal"),
                json={
                    "worker_id": wid,
                    "job_id": app.get("job_id"),
                    "purpose": "screening_confirmed",
                    "channel": "sms",
                },
                timeout=3.0,
            )
        else:
            httpx.patch(
                f"{url}/rest/v1/applications",
                headers=_headers(key, prefer="return=minimal"),
                params={"id": f"eq.{app['id']}"},
                json={"status": "withdrawn"},
                timeout=3.0,
            )
        return {"business": bname, "place": jinfo.get("place") or ""}
    except Exception as exc:
        log.warning("Supabase respond_screening_in_supabase failed: %s", exc)
        return None


def fetch_latest_complaint_reply(phone: str) -> dict[str, Any] | None:
    """Check Supabase `complaints` for an employer reply to any of this worker's applications."""
    url, key = _config()
    if not url or not key or not phone or "PYTEST_CURRENT_TEST" in os.environ:
        return None
    try:
        wid = _find_worker_id(url, key, phone)
        if not wid:
            return None
        resp = httpx.get(
            f"{url}/rest/v1/complaints",
            headers=_headers(key),
            params={
                "select": "id,status,employer_reply,kind,applications!inner(worker_id)",
                "applications.worker_id": f"eq.{wid}",
                "order": "id.desc",
                "limit": "1",
            },
            timeout=3.0,
        )
        resp.raise_for_status()
        rows = resp.json()
        if isinstance(rows, list) and rows:
            return rows[0]
    except Exception as exc:
        log.warning("Supabase fetch_latest_complaint_reply failed: %s", exc)
    return None


def fetch_hired_jobs(phone: str) -> list[dict[str, Any]]:
    """Fetch active `hired` applications + their job dates/title/code from Supabase for `phone`."""
    url, key = _config()
    if not url or not key or not phone or "PYTEST_CURRENT_TEST" in os.environ:
        return []
    try:
        wid = _find_worker_id(url, key, phone)
        if not wid:
            return []
        resp = httpx.get(
            f"{url}/rest/v1/applications",
            headers=_headers(key),
            params={
                "worker_id": f"eq.{wid}",
                "status": "eq.hired",
                "select": "id,job_id,jobs(id,job_code,title,start_date,end_date,job_length)",
                "order": "id.desc",
                "limit": "5",
            },
            timeout=2.5,
        )
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list):
            return []
        out = []
        for r in rows:
            j = r.get("jobs") or {}
            if j:
                out.append(j)
        return out
    except Exception as exc:
        log.warning("Supabase fetch_hired_jobs failed: %s", exc)
        return []
