"""Milestone B3 (test-first): IVR registration state machine and call endpoints."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import ConsentLog, Message, Worker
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


def test_unknown_number_call(client):
    c, _ = client
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}
    r = c.post("/api/phone/calls", json={"from": "+919876540001", "to": "99999"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["behaviour"] == "unknown_number"


def test_missed_call_callback_and_full_registration(client):
    c, SessionTesting = client
    phone = "+919876543211"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    # 1. Dial Kaam Line -> missed call callback
    r_call = c.post(
        "/api/phone/calls",
        json={"from": phone, "to": settings.KAAMLINE_NUMBER},
        headers=headers,
    )
    assert r_call.status_code == 200
    body = r_call.json()
    assert body["behaviour"] == "callback"
    call_id = body["call_id"]
    assert call_id is not None

    # 2. State shows ringing_call
    state = c.get(f"/api/phone/{phone}/state", headers=headers).json()
    assert state["ringing_call"]["id"] == call_id
    assert state["ringing_call"]["purpose"] == "register"
    assert state["registered"] is False

    # 3. Answer callback
    step = c.post(f"/api/phone/calls/{call_id}/answer", headers=headers).json()
    assert step["step"] == "language"
    assert step["expect"] == "dtmf"
    assert step["ended"] is False

    def send_input(**data):
        res = c.post(f"/api/phone/calls/{call_id}/input", data=data, headers=headers)
        assert res.status_code == 200
        return res.json()

    # Language: 2 (English)
    step = send_input(digit="2")
    assert step["step"] == "consent"

    # Consent: 1
    step = send_input(digit="1")
    assert step["step"] == "age"

    # Age: 1 (18+)
    step = send_input(digit="1")
    assert step["step"] == "name"
    assert step["expect"] == "speech"

    # Name + confirm
    step = send_input(text="Raju Kumar")
    assert step["step"] == "name_confirm"
    assert "Raju Kumar" in step["prompt_text"]
    step = send_input(digit="1")
    assert step["step"] == "address"

    # Address + confirm
    step = send_input(text="Rampur, Demo District")
    assert step["step"] == "address_confirm"
    step = send_input(digit="1")
    assert step["step"] == "pincode"

    # Invalid PIN stays on pincode
    step = send_input(digit="000000")
    assert step["step"] == "pincode"

    # Valid demo PIN 999001
    step = send_input(digit="999001")
    assert step["step"] == "work"

    # Work: 2 (construction) + 5 (delivery, driving)
    step = send_input(digit="25#")
    assert step["step"] == "distance"

    # Distance: 2 (10 km)
    step = send_input(digit="2")
    assert step["step"] == "wage"

    # Wage: 400#
    step = send_input(digit="400#")
    assert step["step"] == "safety_word"
    assert step["expect"] == "speech"

    # Safety word + confirm
    step = send_input(text="mango")
    assert step["step"] == "safety_word_confirm"
    step = send_input(digit="1")
    assert step["ended"] is True

    # Verify DB state
    with SessionTesting() as db:
        w = db.scalar(select(Worker).where(Worker.phone == phone))
        assert w is not None
        assert w.status == "active"
        assert w.name == "Raju Kumar"
        assert w.language == "en-IN"
        assert w.pincode == "999001"
        assert w.categories == ["construction", "delivery", "driving"]
        assert w.max_km == 10
        assert w.min_daily_wage == 400
        assert w.is_adult is True
        assert w.safety_word == "mango"

        consent = db.scalar(select(ConsentLog).where(ConsentLog.worker_id == w.id, ConsentLog.purpose == "registration"))
        assert consent is not None

        sms = db.scalar(select(Message).where(Message.phone == phone, Message.template == "registered"))
        assert sms is not None


def test_under_18_ends_politely(client):
    c, SessionTesting = client
    phone = "+919876543212"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    call_id = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{call_id}/answer", headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "2"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "2"}, headers=headers).json()
    assert step["ended"] is True

    with SessionTesting() as db:
        w = db.scalar(select(Worker).where(Worker.phone == phone))
        assert w is None or w.status != "active"
