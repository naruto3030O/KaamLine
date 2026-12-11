"""Tests for Supabase REST integration (jobs fetch, job code lookup, worker upsert)."""
from unittest.mock import MagicMock

from app.models import Worker
from app.services import supabase_sync


def test_fetch_published_jobs_and_find_by_code(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "sb_publishable_test")

    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = [
        {"id": 1, "job_code": "4821", "title": "Mason helper", "category": "construction", "daily_wage": 500, "status": "published"},
        {"id": 2, "job_code": "5310", "title": "Wheat harvest", "category": "farm", "daily_wage": 350, "status": "published"},
    ]
    monkeypatch.setattr(supabase_sync.httpx, "get", lambda *a, **kw: mock_resp)

    jobs = supabase_sync.fetch_published_jobs(["construction"], min_wage=400)
    assert len(jobs) == 1
    assert jobs[0]["job_code"] == "4821"

    # Non-matching category returns [] instead of falling back to all jobs
    assert supabase_sync.fetch_published_jobs(["tailoring"], min_wage=400) == []

    found = supabase_sync.find_job_by_code("4821")
    assert found is not None and found["title"] == "Mason helper"


def test_push_worker_upsert(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "sb_publishable_test")

    captured = []
    mock_resp = MagicMock()
    mock_resp.status_code = 201

    def fake_post(url, **kwargs):
        captured.append((url, kwargs))
        return mock_resp

    monkeypatch.setattr(supabase_sync.httpx, "post", fake_post)

    w = Worker(
        phone="+919100000888",
        name="Vinit",
        pincode="999001",
        language="hi-IN",
        categories=["plumbing"],
        max_km=10,
        min_daily_wage=500,
        is_adult=True,
        safety_word="Sher",
        status="active",
    )
    assert supabase_sync.push_worker(w) is True
    assert captured[0][0] == "https://example.supabase.co/rest/v1/workers"
    assert captured[0][1]["params"] == {"on_conflict": "phone"}
    assert captured[0][1]["json"]["phone"] == "+919100000888"
    assert captured[0][1]["json"]["safety_word"] == "Sher"


def test_supabase_fallback_when_unconfigured(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_SECRET_KEY", raising=False)
    assert supabase_sync.fetch_published_jobs() == []
    assert supabase_sync.find_job_by_code("4821") is None


def test_push_application_sync(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_KEY", "sb_publishable_test")
    monkeypatch.setattr(supabase_sync, "push_worker", lambda w: True)
    monkeypatch.setattr(supabase_sync, "_find_worker_id", lambda url, key, phone: 11)
    monkeypatch.setattr(supabase_sync, "find_job_by_code", lambda code: {"id": 9, "job_code": code})

    posted = []
    mock_resp = MagicMock()
    mock_resp.status_code = 201

    def fake_post(url, **kwargs):
        posted.append((url, kwargs))
        return mock_resp

    monkeypatch.setattr(supabase_sync.httpx, "post", fake_post)

    w = Worker(phone="+919100000888", name="Vinit", language="hi-IN", status="active")
    assert supabase_sync.push_application(w, "7599", "call") is True
    assert any(u.endswith("/rest/v1/consent_log") for u, _ in posted)
    app_calls = [(u, kw) for u, kw in posted if u.endswith("/rest/v1/applications")]
    assert len(app_calls) == 1
    assert app_calls[0][1]["json"] == {"job_id": 9, "worker_id": 11, "status": "applied", "channel": "call"}
