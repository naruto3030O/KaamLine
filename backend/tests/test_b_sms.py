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
