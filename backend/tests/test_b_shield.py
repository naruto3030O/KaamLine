"""Milestone B7: Scam shield, 2-reporter fraud warning broadcast, and scam demo."""
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import Employer, FraudReport, Job, JobAlert, Message, Worker
from app.services import shield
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


def test_scam_demo_and_two_reporter_warning(client):
    c, SessionTesting = client
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}
    p1 = "+919100000701"
    p2 = "+919100000702"
    p3 = "+919100000703"

    with SessionTesting() as db:
        emp = Employer(
            business_name="Shield Test Emp",
            contact_name="Owner",
            email="shield@demo.example",
            phone="+919800000701",
            password_hash="x",
            verification="verified",
        )
        db.add(emp)
        db.flush()
        job = Job(
            employer_id=emp.id,
            job_code="8101",
            title="Helper",
            category="construction",
            description="Work",
            daily_wage=450,
            pay_cycle="daily",
            hours_per_day=8,
            days_per_week=6,
            start_date=date.today(),
            openings=3,
            pincode="999001",
            status="published",
        )
        w1 = Worker(phone=p1, name="W1", pincode="999001", language="en-IN", is_adult=True, safety_word="mango", status="active")
        w2 = Worker(phone=p2, name="W2", pincode="999001", language="en-IN", is_adult=True, safety_word="apple", status="active")
        w3 = Worker(phone=p3, name="W3", pincode="999001", language="en-IN", is_adult=True, safety_word="guava", status="active")
        db.add_all([job, w1, w2, w3])
        db.flush()
        db.add(JobAlert(job_id=job.id, worker_id=w3.id, distance_km=1.0, match_reason="near"))
        db.commit()

    # 1. Trigger scam SMS for w1 -> reply 0 to report
    r_sms = c.post("/api/phone/demo/scam", json={"phone": p1, "type": "sms"}, headers=headers)
    assert r_sms.status_code == 200
    assert r_sms.json()["suspect_number"] == shield.SCAM_DEMO_NUMBER

    r_rep = c.post(f"/api/phone/{p1}/messages", json={"body": "0"}, headers=headers)
    assert r_rep.status_code == 200
    assert "1930" in r_rep.json()["reply"]["body"]

    # 2. Trigger scam call for w2 -> answer (no safety word!) -> press 5 to report
    r_call = c.post("/api/phone/demo/scam", json={"phone": p2, "type": "call"}, headers=headers)
    assert r_call.status_code == 200
    cid = r_call.json()["call_id"]

    step = c.post(f"/api/phone/calls/{cid}/answer", headers=headers).json()
    assert "apple" not in step["prompt_text"]  # scammer does NOT know safety word
    assert "500" in step["prompt_text"]

    end_step = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "5"}, headers=headers).json()
    assert end_step["ended"] is True
    assert "NO safety word" in end_step["prompt_text"]

    # 3. Two distinct reporters -> w3 (alerted in last 30d) gets fraud_warning with last 4 digits only
    with SessionTesting() as db:
        reports = db.scalars(select(FraudReport).where(FraudReport.suspect_number == shield.SCAM_DEMO_NUMBER)).all()
        assert len(reports) == 2

        warn = db.scalar(select(Message).where(Message.phone == p3, Message.template == "fraud_warning"))
        assert warn is not None
        assert "8777" in warn.body
        assert shield.SCAM_DEMO_NUMBER not in warn.body
