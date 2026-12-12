"""Milestone B5: SMS reply handling, returning caller menu, and apply by call."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import Application, ConsentLog, Employer, Job, JobAlert, Worker
from app.services import applications, matching, sms
from tests.conftest import TEST_DB


@pytest.fixture()
def client(test_db):
    u = make_url(settings.DATABASE_URL).set(database=TEST_DB)
    engine = create_engine(u, pool_pre_ping=True)
    SessionTesting = sessionmaker(bind=engine, expire_on_commit=False)

    def _override_db():
        db = SessionTesting()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c, SessionTesting
    app.dependency_overrides.clear()
    engine.dispose()


def _seed_worker_and_job(db, phone: str, job_code: str):
    emp = Employer(
        business_name="Menu Builders",
        contact_name="Owner",
        email=f"{job_code}@demo.example",
        phone=f"+91980000{job_code}",
        password_hash="x",
        verification="verified",
    )
    db.add(emp)
    db.flush()

    job = Job(
        employer_id=emp.id,
        job_code=job_code,
        title="Helper",
        category="construction",
        description="Build",
        daily_wage=500,
        pay_cycle="daily",
        hours_per_day=8,
        days_per_week=6,
        start_date=date.today() + timedelta(days=2),
        openings=2,
        pincode="999001",
        status="published",
    )
    w = Worker(
        phone=phone,
        name="Menu Worker",
        address_text="Rampur",
        pincode="999001",
        language="en-IN",
        categories=["construction"],
        is_adult=True,
        safety_word="lotus",
        status="active",
    )
    db.add_all([job, w])
    db.flush()
    db.add(JobAlert(job_id=job.id, worker_id=w.id, distance_km=1.0, match_reason="near"))
    db.commit()
    return w, job


def test_sms_reply_apply_and_screening(client, monkeypatch):
    c, SessionTesting = client
    phone = "+919100000501"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        w, job = _seed_worker_and_job(db, phone, "6101")
        w_id, j_id = w.id, job.id
        sms.send_sms(
            db,
            phone,
            "job_alert",
            "en-IN",
            {"job_code": "6101", "title": "Helper", "wage": 500, "hours": 8, "days": 6, "village": "Rampur", "km": 1},
            job_id=j_id,
        )
        db.commit()

    applied_calls = []

    def fake_apply(db, worker_id, job_id, channel):
        applied_calls.append((worker_id, job_id, channel))
        app_row = Application(job_id=job_id, worker_id=worker_id, channel=channel, status="applied")
        db.add(app_row)
        db.flush()
        return app_row

    monkeypatch.setattr(applications, "apply", fake_apply)

    r = c.post(f"/api/phone/{phone}/messages", json={"body": "1"}, headers=headers)
    assert r.status_code == 200
    assert "Applied for job 6101" in r.json()["reply"]["body"]
    assert applied_calls == [(w_id, j_id, "sms")]

    with SessionTesting() as db:
        app_row = db.scalar(select(Application).where(Application.worker_id == w_id, Application.job_id == j_id))
        assert app_row is not None
        sms.send_sms(
            db,
            phone,
            "screening_invite",
            "en-IN",
            {"business": "Menu Builders", "date_time": "10 AM", "place": "Site"},
            job_id=j_id,
            application_id=app_row.id,
        )
        db.commit()

    confirmed = []
    monkeypatch.setattr(applications, "confirm_screening", lambda db, aid: confirmed.append(aid))
    r2 = c.post(f"/api/phone/{phone}/messages", json={"body": "1"}, headers=headers)
    assert r2.status_code == 200
    assert "Confirmed!" in r2.json()["reply"]["body"]
    assert len(confirmed) == 1


def test_returning_menu_jobs_check_and_delete(client, monkeypatch):
    monkeypatch.setattr("app.services.supabase_sync.push_worker", lambda w: True)
    c, SessionTesting = client
    phone = "+919100000502"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        w, job = _seed_worker_and_job(db, phone, "6102")
        w_id, j_id = w.id, job.id

    monkeypatch.setattr(
        matching,
        "jobs_for_worker",
        lambda db, wid, limit=10: [
            {"id": j_id, "job_code": "6102", "title": "Helper", "daily_wage": 500},
            {"id": 999999, "job_code": "6199", "title": "Painter", "daily_wage": 650},
        ],
    )
    monkeypatch.setattr(
        applications,
        "apply",
        lambda db, wid, jid, ch: Application(job_id=jid, worker_id=wid, channel=ch, status="applied"),
    )

    # Connect to menu (asks for secret word first)
    res = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()
    assert res["behaviour"] == "connect"
    cid = res["call_id"]

    ans = c.post(f"/api/phone/calls/{cid}/answer", headers=headers).json()
    assert ans["step"] == "menu_verify_secret"
    assert "Menu Worker" in ans["prompt_text"]

    ver = c.post(f"/api/phone/calls/{cid}/input", data={"text": "lotus"}, headers=headers).json()
    assert ver["step"] == "menu"
    assert "Menu Worker" in ver["prompt_text"]

    # 1 -> jobs near me -> 2 (next job) -> apply to Helper (6102)
    s1 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert s1["step"] == "menu_jobs"
    s_next = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "2"}, headers=headers).json()
    assert s_next["step"] == "menu_jobs"
    assert s1["prompt_text"] != s_next["prompt_text"]
    # If 6102 was shown first, go back to it; otherwise it's currently selected as s_next
    if "6102" in s1["prompt_text"] or "Helper" in s1["prompt_text"]:
        c.post(f"/api/phone/calls/{cid}/input", data={"digit": "0"}, headers=headers)
        c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers)
    s2 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert "Applied!" in s2["prompt_text"]

    # 0 -> menu -> 4 -> check job code 6102
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "0"}, headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "4"}, headers=headers)
    s3 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "6102"}, headers=headers).json()
    assert "6102" in s3["prompt_text"]
    assert "real" in s3["prompt_text"]

    # 0 -> menu -> 3 -> 5 -> update wage to 650
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "0"}, headers=headers)
    e1 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "3"}, headers=headers).json()
    assert e1["step"] == "menu_edit"
    e2 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "5"}, headers=headers).json()
    assert e2["step"] == "menu_edit_wage"
    e3 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "650#"}, headers=headers).json()
    assert e3["step"] == "menu_edit_saved"
    with SessionTesting() as db:
        assert db.get(Worker, w_id).min_daily_wage == 650


def test_menu_finds_local_jobs_and_decrements_openings(client, monkeypatch):
    monkeypatch.setattr("app.services.supabase_sync.fetch_published_jobs", lambda *a, **kw: [])
    monkeypatch.setattr("app.services.supabase_sync.decrement_job_openings", lambda *a, **kw: True)
    monkeypatch.setattr(matching, "jobs_for_worker", lambda db, wid, limit=10: [])
    monkeypatch.setattr(
        applications,
        "apply",
        lambda db, wid, jid, ch: Application(job_id=jid, worker_id=wid, channel=ch, status="applied"),
    )

    c, SessionTesting = client
    phone = "+919100000599"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        _, job = _seed_worker_and_job(db, phone, "6198")
        job.openings = 2
        job.daily_wage = 950
        db.commit()
        jid = job.id

    res = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()
    cid = res["call_id"]
    c.post(f"/api/phone/calls/{cid}/answer", headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"text": "lotus"}, headers=headers)

    s1 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert s1["step"] == "menu_jobs"
    assert "6198" in s1["prompt_text"] or "950" in s1["prompt_text"]

    s2 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert "Applied!" in s2["prompt_text"]

    with SessionTesting() as db:
        assert db.get(Job, jid).openings == 1


def test_menu_complaint_code_and_reminder_call(client, monkeypatch):
    import re
    monkeypatch.setattr("app.services.supabase_sync.fetch_published_jobs", lambda *a, **kw: [])
    monkeypatch.setattr("app.services.supabase_sync.decrement_job_openings", lambda *a, **kw: True)
    monkeypatch.setattr("app.services.supabase_sync.push_application", lambda *a, **kw: True)
    monkeypatch.setattr(matching, "jobs_for_worker", lambda db, wid, limit=10: [])
    monkeypatch.setattr(
        applications,
        "apply",
        lambda db, wid, jid, ch: Application(job_id=jid, worker_id=wid, channel=ch, status="applied"),
    )

    c, SessionTesting = client
    phone = "+919100000588"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        _, job = _seed_worker_and_job(db, phone, "6188")
        job.daily_wage = 960
        job.openings = 2
        sms.send_sms(
            db,
            phone,
            "job_alert",
            "en-IN",
            {"job_code": "6188", "title": "Helper", "wage": 960, "hours": 8, "days": 6, "village": "Rampur", "km": 1},
            job_id=job.id,
        )
        db.commit()
        jid = job.id

    # 1. File complaint via menu 2 -> receives 4-digit complaint code, then check it via menu 5
    res = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()
    cid = res["call_id"]
    c.post(f"/api/phone/calls/{cid}/answer", headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"text": "lotus"}, headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "2"}, headers=headers)
    comp_res = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    m = re.search(r"\b(\d{4})\b", comp_res["prompt_text"])
    assert m is not None
    comp_code = m.group(1)

    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "0"}, headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "5"}, headers=headers)
    chk = c.post(f"/api/phone/calls/{cid}/input", data={"digit": comp_code}, headers=headers).json()
    assert comp_code in chk["prompt_text"]

    # Check past job applications status via menu 6
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "0"}, headers=headers)
    apps_res = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "6"}, headers=headers).json()
    assert apps_res["step"] == "menu_apps"

    # 2. Trigger reminder call (delay_seconds=0) -> answer -> 1 (Yes) applies and ends call
    rem = c.post("/api/phone/demo/run-reminders", json={"phone": phone, "delay_seconds": 0}, headers=headers).json()
    assert rem["triggered"] == 1
    state = c.get(f"/api/phone/{phone}/state", headers=headers).json()
    rem_cid = state["ringing_call"]["id"]
    ans = c.post(f"/api/phone/calls/{rem_cid}/answer", headers=headers).json()
    assert ans["step"] == "job_reminder"
    done = c.post(f"/api/phone/calls/{rem_cid}/input", data={"digit": "1"}, headers=headers).json()
    assert done["ended"] is True

    with SessionTesting() as db:
        assert db.get(Job, jid).openings == 1
