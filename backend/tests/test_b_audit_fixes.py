"""Regression tests for critical worker-side & phone simulator bug fixes."""
import re
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import AgentEvent, Application, Call, Complaint, Employer, Job, JobAlert, Message, Worker
from app.services import ai_agent, sms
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


def _seed_emp_and_job(db, code: str, *, title: str = "Mason", category: str = "construction", openings: int = 2):
    emp = Employer(
        business_name=f"Builder {code}",
        contact_name="Owner",
        email=f"emp_{code}@demo.example",
        phone=f"+91981000{code[-4:]}",
        password_hash="x",
        verification="verified",
    )
    db.add(emp)
    db.flush()
    job = Job(
        employer_id=emp.id,
        job_code=code,
        title=title,
        category=category,
        description="Site work",
        daily_wage=550,
        pay_cycle="daily",
        hours_per_day=8,
        days_per_week=6,
        start_date=date.today() + timedelta(days=1),
        openings=openings,
        pincode="999001",
        status="published",
    )
    db.add(job)
    db.flush()
    return emp, job


def test_classic_ivr_speech_at_language_does_not_switch_to_ai(client):
    c, _ = client
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}
    cid = c.post("/api/phone/calls", json={"from": "+919100010001", "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    ans = c.post(f"/api/phone/calls/{cid}/answer", headers=headers).json()
    assert ans["step"] == "language"

    step = c.post(f"/api/phone/calls/{cid}/input", data={"text": "hello hindi"}, headers=headers).json()
    assert step["step"] == "language"
    assert step["step"] != "ai_chat"


def test_ai_cannot_activate_underage_or_incomplete_and_no_duplicate_sms(client, monkeypatch):
    c, SessionTesting = client
    phone = "+919100010002"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        _seed_emp_and_job(db, "9101", title="Warehouse Helper", category="factory")
        db.commit()

    turns = iter([
        {
            "reply": "Aapki umar 18 se kam hai, par chalo save kar liya.",
            "language": "hi-IN",
            "updates": {"name": "Kid", "address_text": "Rampur", "is_adult": False, "categories": ["factory"], "max_km": "invalid", "safety_word": "tiger"},
            "action": "finish_call",
        },
    ])
    monkeypatch.setattr(ai_agent, "_call_groq_json", lambda msgs: next(turns))

    cid = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER, "mode": "ai"}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{cid}/answer", headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers)
    end_step = c.post(f"/api/phone/calls/{cid}/input", data={"text": "Meri umar 16 saal hai, word tiger"}, headers=headers).json()
    assert end_step["ended"] is True

    with SessionTesting() as db:
        w = db.scalar(select(Worker).where(Worker.phone == phone))
        assert w is not None
        assert w.status != "active"
        assert w.is_adult is False

    # Ended call must ignore late input / re-answer without reopening
    reans = c.post(f"/api/phone/calls/{cid}/answer", headers=headers).json()
    assert reans["ended"] is True
    late = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert late["ended"] is True


def test_single_applied_sms_from_menu_and_sms(client, monkeypatch):
    monkeypatch.setattr("app.services.supabase_sync.push_application", lambda *a, **kw: True)
    monkeypatch.setattr("app.services.supabase_sync.fetch_published_jobs", lambda *a, **kw: [])
    c, SessionTesting = client
    p_call = "+919100010003"
    p_sms = "+919100010004"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        _, j1 = _seed_emp_and_job(db, "9102")
        _, j2 = _seed_emp_and_job(db, "9103")
        w1 = Worker(phone=p_call, name="Call Worker", address_text="Rampur", pincode="999001", language="en-IN", categories=["construction"], is_adult=True, status="active")
        w2 = Worker(phone=p_sms, name="SMS Worker", address_text="Rampur", pincode="999001", language="en-IN", categories=["construction"], is_adult=True, status="active")
        db.add_all([w1, w2])
        db.flush()
        db.add(JobAlert(job_id=j1.id, worker_id=w1.id, distance_km=1.0, match_reason="near"))
        db.add(JobAlert(job_id=j2.id, worker_id=w2.id, distance_km=1.0, match_reason="near"))
        sms.send_sms(db, p_sms, "job_alert", "en-IN", {"job_code": "9103", "title": "Mason", "wage": 550, "hours": 8, "days": 6, "village": "Rampur", "km": 1}, job_id=j2.id)
        db.commit()
        j1_id, j2_id = j1.id, j2.id

    # Menu apply -> exactly 1 applied SMS
    cid = c.post("/api/phone/calls", json={"from": p_call, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{cid}/answer", headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers)

    # SMS apply -> exactly 1 applied SMS
    r_sms = c.post(f"/api/phone/{p_sms}/messages", json={"body": "1"}, headers=headers)
    assert r_sms.status_code == 200
    assert "Applied for job 9103" in r_sms.json()["reply"]["body"]

    with SessionTesting() as db:
        call_applied_msgs = db.scalars(select(Message).where(Message.phone == p_call, Message.template == "applied", Message.job_id == j1_id)).all()
        sms_applied_msgs = db.scalars(select(Message).where(Message.phone == p_sms, Message.template == "applied", Message.job_id == j2_id)).all()
        assert len(call_applied_msgs) == 1
        assert len(sms_applied_msgs) == 1


def test_screening_checkin_issue_reply_does_not_crash(client):
    c, SessionTesting = client
    phone = "+919100010005"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        _, job = _seed_emp_and_job(db, "9104")
        w = Worker(phone=phone, name="Screening Worker", pincode="999001", language="en-IN", categories=["construction"], is_adult=True, status="active")
        db.add(w)
        db.flush()
        app_row = Application(job_id=job.id, worker_id=w.id, status="screening", channel="sms")
        db.add(app_row)
        db.flush()
        sms.send_sms(db, phone, "screening_checkin", "en-IN", {"business": "Builder 9104"}, job_id=job.id, application_id=app_row.id)
        db.commit()

    r = c.post(f"/api/phone/{phone}/messages", json={"body": "2"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["reply"]["template"] == "followup_calling"

    with SessionTesting() as db:
        ev = db.scalar(select(AgentEvent).where(AgentEvent.action == "screening_issue_reported"))
        assert ev is not None
        ring = db.scalar(select(Call).where(Call.phone == phone, Call.status == "ringing"))
        assert ring is not None and ring.step == "menu_wage_issue"


def test_complaint_job_selection_and_exact_status_lookup(client):
    c, SessionTesting = client
    phone = "+919100010006"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        _, j_old = _seed_emp_and_job(db, "9105", title="Older Mason")
        _, j_new = _seed_emp_and_job(db, "9106", title="Newer Painter")
        w = Worker(phone=phone, name="TwoJob Worker", pincode="999001", language="en-IN", categories=["construction"], is_adult=True, status="active")
        db.add(w)
        db.flush()
        a_old = Application(job_id=j_old.id, worker_id=w.id, status="hired", channel="call")
        a_new = Application(job_id=j_new.id, worker_id=w.id, status="hired", channel="call")
        db.add_all([a_old, a_new])
        db.commit()
        a_old_id, a_new_id = a_old.id, a_new.id

    cid = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{cid}/answer", headers=headers)
    pick_step = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "2"}, headers=headers).json()
    assert pick_step["step"] == "menu_complaint_job"
    assert "9105" in pick_step["prompt_text"] and "9106" in pick_step["prompt_text"]

    # Pick choice 2 (older job 9105) -> press 1 (paid_less)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "2"}, headers=headers)
    saved = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    comp_code = re.search(r"\b(\d{4})\b", saved["prompt_text"]).group(1)

    with SessionTesting() as db:
        comp_old = db.scalar(select(Complaint).where(Complaint.application_id == a_old_id))
        assert comp_old is not None and comp_old.kind == "paid_less"
        comp_old.status = "resolved"
        comp_old.employer_reply = "Paid remaining Rs 100 today"
        # Add an unrelated newer complaint on a_new_id to prove lookup does NOT grab latest unrelated complaint!
        db.add(Complaint(application_id=a_new_id, kind="unsafe", status="open", employer_reply="Wrong reply"))
        db.commit()

    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "0"}, headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "5"}, headers=headers)
    chk = c.post(f"/api/phone/calls/{cid}/input", data={"digit": comp_code}, headers=headers).json()
    assert "resolved" in chk["prompt_text"]
    assert "Paid remaining Rs 100 today" in chk["prompt_text"]
    assert "Wrong reply" not in chk["prompt_text"]


def test_paused_resumes_on_call_and_delete_cleans_data(client, monkeypatch):
    monkeypatch.setattr("app.services.supabase_sync.push_worker", lambda *a, **kw: True)
    c, SessionTesting = client
    phone = "+919100010007"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        w = Worker(phone=phone, name="PauseDelete", address_text="Rampur", pincode="999001", language="en-IN", categories=["construction"], is_adult=True, status="paused")
        db.add(w)
        db.flush()
        sms.send_sms(db, phone, "registered", "en-IN", {"name": "PauseDelete"})
        db.commit()

    cid = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    ans = c.post(f"/api/phone/calls/{cid}/answer", headers=headers).json()
    assert "active again" in ans["prompt_text"].lower()

    with SessionTesting() as db:
        assert db.scalar(select(Worker).where(Worker.phone == phone)).status == "active"

    # Trigger full delete via menu -> 3? No, menu doesn't route delete yet unless menu_edit/delete step, test direct delete steps via menu context or verify delete_confirm_1
    with SessionTesting() as db:
        call_row = db.get(Call, cid)
        call_row.step = "delete_confirm_1"
        db.commit()

    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers)
    done = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert done["ended"] is True

    with SessionTesting() as db:
        w = db.scalar(select(Worker).where(Worker.phone == phone))
        assert w.status == "deleted"
        assert w.name is None and w.pincode is None and w.categories == []
        msgs = db.scalars(select(Message).where(Message.phone == phone)).all()
        assert all(m.body == "[deleted by user]" for m in msgs)
        del_ev = db.scalar(select(AgentEvent).where(AgentEvent.worker_id == w.id, AgentEvent.action == "worker_deleted_data"))
        assert del_ev is not None and "phone" not in (del_ev.detail or {})


def test_prod_rejects_default_sim_key(client, monkeypatch):
    c, _ = client
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    r = c.get("/api/phone/+919100010099/state", headers={"X-Sim-Key": "dev-sim-key"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "BAD_SIM_KEY"


def test_hired_worker_blocked_from_menu_code_sms_screening_and_reminders(client, monkeypatch):
    monkeypatch.setattr("app.services.supabase_sync.fetch_published_jobs", lambda *a, **kw: [])
    monkeypatch.setattr("app.services.supabase_sync.fetch_worker_applications", lambda *a, **kw: [])
    monkeypatch.setattr("app.services.supabase_sync.fetch_hired_jobs", lambda *a, **kw: [])
    c, SessionTesting = client
    phone = "+919100010088"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        _, j_hired = _seed_emp_and_job(db, "9201", title="Active Mason")
        _, j_other = _seed_emp_and_job(db, "9202", title="Other Painter")
        _, j_screen = _seed_emp_and_job(db, "9203", title="Screening Helper")
        w = Worker(phone=phone, name="Hired Worker", address_text="Rampur", pincode="999001", language="en-IN", categories=["construction"], is_adult=True, status="active")
        db.add(w)
        db.flush()
        db.add(Application(job_id=j_hired.id, worker_id=w.id, status="hired", channel="call"))
        a_screen = Application(job_id=j_screen.id, worker_id=w.id, status="screening", channel="sms")
        db.add(a_screen)
        db.flush()
        sms.send_sms(db, phone, "screening_invite", "en-IN", {"business": "Builder", "date_time": "16 Dec, 10:00 AM", "place": "Site"}, job_id=j_screen.id, application_id=a_screen.id)
        sms.send_sms(db, phone, "job_alert", "en-IN", {"job_code": "9202", "title": "Other Painter", "wage": 550, "hours": 8, "days": 6, "village": "Rampur", "km": 1}, job_id=j_other.id)
        db.commit()
        j_other_id = j_other.id

    # 1. SMS reply 1 9202 -> blocked with already_hired
    r_sms = c.post(f"/api/phone/{phone}/messages", json={"body": "1 9202"}, headers=headers)
    assert r_sms.status_code == 200
    assert r_sms.json()["reply"]["template"] == "already_hired"
    assert "9201" in r_sms.json()["reply"]["body"]

    # 2. SMS reply 1 to screening_invite -> blocked with already_hired
    r_scr = c.post(f"/api/phone/{phone}/messages", json={"body": "1"}, headers=headers)
    assert r_scr.status_code == 200
    assert r_scr.json()["reply"]["template"] == "already_hired"

    # 3. Voice menu 1 ("jobs near me") -> explains already hired
    cid = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{cid}/answer", headers=headers)
    m1 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert "already hired" in m1["prompt_text"].lower() and "9201" in m1["prompt_text"]

    # 4. Voice menu 4 (apply by code 9202) -> refuses with already hired
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "0"}, headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "4"}, headers=headers)
    chk = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "9202"}, headers=headers).json()
    assert "9201" in chk["prompt_text"]
    app_try = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert "already hired" in app_try["prompt_text"].lower() and "9201" in app_try["prompt_text"]

    with SessionTesting() as db:
        from app.services import ivr

        assert db.scalar(select(Application).where(Application.job_id == j_other_id)) is None
        assert ivr.trigger_job_reminders(db, delay_seconds=0, phone=phone) == 0
