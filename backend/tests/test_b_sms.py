"""Milestone B2: SMS templates, sms.py service, and /api/phone message endpoints."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import Worker
from app.services.sms import send_sms
from app.services.templates import normalize_digits, render_template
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


def test_templates_and_digit_normalization():
    assert normalize_digits("  १ 4821 ") == "1 4821"
    en_alert = render_template(
        "job_alert",
        "en-IN",
        {"job_code": "4821", "title": "Mason", "wage": 500, "hours": 8, "days": 6, "village": "Rampur", "km": 2},
    )
    assert "4821" in en_alert
    assert en_alert.endswith("Kaam Line never asks for money.")

    hi_invite = render_template(
        "screening_invite",
        "hi-IN",
        {"business": "Sharma Builders", "date_time": "10 AM", "place": "Gate 2"},
    )
    assert "काम लाइन कभी पैसे नहीं मांगती।" in hi_invite


def test_sim_key_required(client):
    c, _ = client
    r = c.get("/api/phone/+919100000099/state")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "BAD_SIM_KEY"


def test_sms_send_state_inbox_and_reply(client):
    c, SessionTesting = client
    phone = "+919100000099"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        w = Worker(
            phone=phone,
            name="Test Worker",
            pincode="999001",
            language="en-IN",
            categories=["construction"],
            is_adult=True,
            status="active",
        )
        db.add(w)
        db.flush()
        msg_id = send_sms(db, phone, "registered", "en-IN", {"name": "Test Worker"})
        db.commit()
        assert msg_id > 0

    # State shows 1 unread SMS and registered=True
    state = c.get(f"/api/phone/{phone}/state", headers=headers)
    assert state.status_code == 200
    assert state.json() == {"ringing_call": None, "unread_count": 1, "registered": True}

    # Fetching messages marks them read
    msgs = c.get(f"/api/phone/{phone}/messages", headers=headers)
    assert msgs.status_code == 200
    data = msgs.json()
    assert len(data) == 1
    assert data[0]["direction"] == "out"
    assert data[0]["sender"] == settings.SMS_SENDER_ID
    assert "Welcome Test Worker!" in data[0]["body"]

    state_after = c.get(f"/api/phone/{phone}/state", headers=headers)
    assert state_after.json()["unread_count"] == 0

    # Unknown text triggers help SMS
    r_help = c.post(f"/api/phone/{phone}/messages", json={"body": "hello"}, headers=headers)
    assert r_help.status_code == 200
    assert "Reply 1=" in r_help.json()["reply"]["body"]

    # Local-script digit '९' pauses alerts
    r_pause = c.post(f"/api/phone/{phone}/messages", json={"body": "९"}, headers=headers)
    assert r_pause.status_code == 200
    assert "paused" in r_pause.json()["reply"]["body"].lower()

    with SessionTesting() as db:
        w_db = db.query(Worker).filter(Worker.phone == phone).one()
        assert w_db.status == "paused"


def test_sms_apply_checks_and_decrements_openings(client, monkeypatch):
    import random
    from datetime import date, timedelta
    from app.models import Employer, Job, Pincode
    from app.services import applications, supabase_sync

    c, SessionTesting = client
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}
    tag = str(random.randint(1000, 9999))
    p1 = f"+9198{tag}0001"
    p2 = f"+9198{tag}0002"
    emp_phone = f"+9198{tag}0099"
    jcode = tag

    monkeypatch.setattr(supabase_sync, "decrement_job_openings", lambda *a, **kw: True)
    monkeypatch.setattr(
        applications,
        "apply",
        lambda db, wid, jid, ch: applications.Application(job_id=jid, worker_id=wid, channel=ch, status="applied"),
    )

    with SessionTesting() as db:
        if db.get(Pincode, "999001") is None:
            db.add(Pincode(pincode="999001", district="Demo", state="Demo", lat=28.6, lng=77.2))
            db.flush()
        emp = Employer(
            business_name="Openings Builders",
            contact_name="Owner",
            email=f"openings_{tag}@example.com",
            phone=emp_phone,
            password_hash="x",
        )
        db.add(emp)
        db.flush()
        job = Job(
            employer_id=emp.id,
            job_code=jcode,
            title="Helper",
            category="construction",
            description="Help",
            daily_wage=500,
            pay_cycle="daily",
            hours_per_day=8,
            days_per_week=6,
            start_date=date.today() + timedelta(days=1),
            openings=1,
            pincode="999001",
            status="published",
        )
        w1 = Worker(phone=p1, name="W1", pincode="999001", language="en-IN", is_adult=True, status="active")
        w2 = Worker(phone=p2, name="W2", pincode="999001", language="en-IN", is_adult=True, status="active")
        db.add_all([job, w1, w2])
        db.flush()
        jid = job.id
        send_sms(db, p1, "job_alert", "en-IN", {"job_code": jcode, "title": "Helper", "wage": 500, "hours": 8, "days": 6, "village": "Rampur", "km": 1}, job_id=jid)
        send_sms(db, p2, "job_alert", "en-IN", {"job_code": jcode, "title": "Helper", "wage": 500, "hours": 8, "days": 6, "village": "Rampur", "km": 1}, job_id=jid)
        db.commit()

    # Worker 1 replies 1 -> succeeds
    r1 = c.post(f"/api/phone/{p1}/messages", json={"body": "1"}, headers=headers)
    assert r1.status_code == 200
    assert f"Applied for job {jcode}" in r1.json()["reply"]["body"]

    with SessionTesting() as db:
        assert db.get(Job, jid).status == "published"   # stays open until the employer hires or closes it

    # Worker 2 replies 1 -> also applies: applying does not fill the opening, only a hire does
    # (one database, 2026-12-13). The employer picks between the applicants.
    r2 = c.post(f"/api/phone/{p2}/messages", json={"body": "1"}, headers=headers)
    assert r2.status_code == 200
    assert f"Applied for job {jcode}" in r2.json()["reply"]["body"]


def test_sms_code_01_yes_and_02_no(client, monkeypatch):
    import random
    from datetime import date, timedelta
    from app.models import Employer, Job, Pincode
    from app.services import applications, supabase_sync

    c, SessionTesting = client
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}
    tag = str(random.randint(1000, 9999))
    p1 = f"+9197{tag}0001"
    p2 = f"+9197{tag}0002"
    jcode = tag

    monkeypatch.setattr(supabase_sync, "decrement_job_openings", lambda *a, **kw: True)
    monkeypatch.setattr(supabase_sync, "push_application", lambda *a, **kw: True)
    monkeypatch.setattr(
        applications,
        "apply",
        lambda db, wid, jid, ch: applications.Application(job_id=jid, worker_id=wid, channel=ch, status="applied"),
    )

    with SessionTesting() as db:
        if db.get(Pincode, "999001") is None:
            db.add(Pincode(pincode="999001", district="Demo", state="Demo", lat=28.6, lng=77.2))
            db.flush()
        emp = Employer(
            business_name="Code Reply Builders",
            contact_name="Owner",
            email=f"codereply_{tag}@example.com",
            phone=f"+9197{tag}0099",
            password_hash="x",
        )
        db.add(emp)
        db.flush()
        job = Job(
            employer_id=emp.id,
            job_code=jcode,
            title="Helper",
            category="construction",
            description="Help",
            daily_wage=500,
            pay_cycle="daily",
            hours_per_day=8,
            days_per_week=6,
            start_date=date.today() + timedelta(days=1),
            openings=2,
            pincode="999001",
            status="published",
        )
        w1 = Worker(phone=p1, name="W1", pincode="999001", language="en-IN", is_adult=True, status="active")
        w2 = Worker(phone=p2, name="W2", pincode="999001", language="en-IN", is_adult=True, status="active")
        db.add_all([job, w1, w2])
        db.commit()

    # <code>-01 -> Yes / Apply
    r_yes = c.post(f"/api/phone/{p1}/messages", json={"body": f"{jcode}-01"}, headers=headers)
    assert r_yes.status_code == 200
    assert f"Applied for job {jcode}" in r_yes.json()["reply"]["body"]

    # <code>-02 -> No / Decline
    r_no = c.post(f"/api/phone/{p2}/messages", json={"body": f"{jcode}-02"}, headers=headers)
    assert r_no.status_code == 200
    assert jcode in r_no.json()["reply"]["body"]
