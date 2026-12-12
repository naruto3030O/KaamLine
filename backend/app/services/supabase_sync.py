"""Supabase REST API integration for reading published jobs and pushing worker profiles."""
import logging
import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

from app.models import Worker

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
                "select": "status,jobs(job_code,title)",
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
