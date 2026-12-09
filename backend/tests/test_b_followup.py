"""Milestone B6: Follow-up SMS, follow-up call with safety word, and complaint creation."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import Application, Complaint, Employer, FollowUp, Job, Message, Worker
from app.services import followup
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


def test_hired_followup_and_complaint_flow(client):
    c, SessionTesting = client
    phone = "+919100000601"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    with SessionTesting() as db:
        emp = Employer(
            business_name="Followup Builders",
            contact_name="Owner",
            email="fu@demo.example",
            phone="+919800000601",
            password_hash="x",
            verification="verified",
        )
        db.add(emp)
        db.flush()
        job = Job(
            employer_id=emp.id,
            job_code="7101",
            title="Mason",
            category="construction",
            description="Wall",
            daily_wage=500,
            pay_cycle="weekly",
            hours_per_day=8,
            days_per_week=6,
            start_date=date.today(),
            openings=2,
            pincode="999001",
            status="published",
        )
        w = Worker(
            phone=phone,
            name="Sita Devi",
            pincode="999001",
            language="en-IN",
            categories=["construction"],
            is_adult=True,
            safety_word="sunflower",
            status="active",
        )
        db.add_all([job, w])
        db.flush()
        app_row = Application(
            job_id=job.id,
            worker_id=w.id,
            status="hired",
            channel="sms",
            agreed_daily_wage=500,
        )
        db.add(app_row)
        db.flush()
        app_id = app_row.id

        followup.on_hired(db, app_id)
        db.commit()

        fus = db.scalars(select(FollowUp).where(FollowUp.application_id == app_id)).all()
        assert {f.kind for f in fus} == {"day3", "day30"}

    # Demo runner triggers due followups
    r_run = c.post("/api/phone/demo/run-followups", json={}, headers=headers)
    assert r_run.status_code == 200
    assert r_run.json()["triggered"] >= 1

    # State shows ringing followup call
    state = c.get(f"/api/phone/{phone}/state", headers=headers).json()
    assert state["ringing_call"] is not None
    assert state["ringing_call"]["purpose"] == "followup"
    call_id = state["ringing_call"]["id"]

    # Answer starts with worker's safety word
    step = c.post(f"/api/phone/calls/{call_id}/answer", headers=headers).json()
    assert "sunflower" in step["prompt_text"]

    # Press 2 -> paid_less -> creates Complaint + mentions SAMADHAN / 14434
    end_step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "2"}, headers=headers).json()
    assert end_step["ended"] is True
    assert "14434" in end_step["prompt_text"]

    with SessionTesting() as db:
        comp = db.scalar(select(Complaint).where(Complaint.application_id == app_id))
        assert comp is not None
        assert comp.kind == "paid_less"

        sms_row = db.scalar(select(Message).where(Message.phone == phone, Message.template == "followup_check"))
        assert sms_row is not None
