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


def test_missed_call_callback_and_full_registration(client, monkeypatch):
    monkeypatch.setattr("app.services.supabase_sync.push_worker", lambda w: True)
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

    # Mismatched demo PIN 999002 (Sitapur Khurd vs Rampur) warns the user -> 2 to re-enter
    step = send_input(digit="999002")
    assert step["step"] == "pincode_confirm"
    assert "different from the area" in step["prompt_text"]
    step = send_input(digit="2")
    assert step["step"] == "pincode"
    # Matching demo PIN 999001 (Rampur) confirms cleanly without mismatch warning
    step = send_input(digit="999001")
    assert step["step"] == "pincode_confirm"
    assert "different from the area" not in step["prompt_text"]
    assert "Rampur" in step["prompt_text"]
    step = send_input(digit="1")
    assert step["step"] == "work"

    # Work (voice-only): speak work type -> confirm -> work_more (1 continue) -> distance
    step = send_input(text="construction and delivery")
    assert step["step"] == "work_voice_confirm"
    step = send_input(digit="1")
    assert step["step"] == "work_more"
    step = send_input(digit="1")
    assert step["step"] == "distance"

    # Distance (voice-only): 10 km + confirm -> daily_hours (no wage step)
    step = send_input(text="10 km")
    assert step["step"] == "distance_confirm"
    step = send_input(digit="1")
    assert step["step"] == "daily_hours"
    assert step["expect"] == "speech"

    # Daily hours (voice-only): 8 hours + confirm
    step = send_input(text="8 hours")
    assert step["step"] == "daily_hours_confirm"
    step = send_input(digit="1")
    assert step["step"] == "weekly_days"

    # Weekly days: 2 (6 days) + confirm -> ends politely with 1800 1800 callback message (no secret word)
    step = send_input(digit="2")
    assert step["step"] == "weekly_days_confirm"
    step = send_input(digit="1")
    assert step["ended"] is True
    assert "1800 1800" in step["prompt_text"]

    # Verify DB state
    with SessionTesting() as db:
        w = db.scalar(select(Worker).where(Worker.phone == phone))
        assert w is not None
        assert w.status == "active"
        assert w.name == "Raju Kumar"
        assert w.language == "en-IN"
        assert w.pincode == "999001"
        assert w.categories == ["construction", "delivery"]
        assert w.max_km == 10
        assert w.min_daily_wage == 0
        assert w.is_adult is True
        assert w.safety_word is None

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


def test_groq_answer_and_sarvam_tts_in_ivr(client, monkeypatch):
    from app.services import ivr as ivr_svc

    c, _ = client
    phone = "+919876543219"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    call_id = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{call_id}/answer", headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "2"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)

    monkeypatch.setattr(ivr_svc.ivr_guard, "judge", lambda q, lang, step: ("step", None))
    monkeypatch.setattr(ivr_svc.nlu, "answer_worker_question", lambda q, lang, step: "Kaam Line is 100% free.")
    tts_calls = []
    monkeypatch.setattr(ivr_svc.sarvam, "tts", lambda txt, lang: tts_calls.append((txt, lang)) or "/api/phone/audio/mock")

    step = c.post(f"/api/phone/calls/{call_id}/input", data={"text": "Do I have to pay?"}, headers=headers).json()
    assert step["step"] == "name"
    assert "Kaam Line is 100% free." in step["prompt_text"]
    assert step["audio_url"] == "/api/phone/audio/mock"
    assert any("Kaam Line is 100% free." in txt for txt, _ in tts_calls)


def test_resume_incomplete_registration_after_name_and_address(client):
    c, _ = client
    phone = "+919876543221"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    call_id = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{call_id}/answer", headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "2"}, headers=headers)  # en-IN
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)  # consent
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)  # age >= 18
    c.post(f"/api/phone/calls/{call_id}/input", data={"text": "Mohan"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)  # name_confirm
    c.post(f"/api/phone/calls/{call_id}/input", data={"text": "Rampur"}, headers=headers)
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers).json()  # address_confirm -> pincode
    assert step["step"] == "pincode"

    # Drop call before finishing registration
    c.post(f"/api/phone/calls/{call_id}/hangup", headers=headers)

    # Dial again -> resumes at pincode with incomplete-registration notice
    call_id2 = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    resumed = c.post(f"/api/phone/calls/{call_id2}/answer", headers=headers).json()
    assert resumed["step"] == "pincode"
    assert "not complete yet" in resumed["prompt_text"]


def test_want_to_learn_and_work_groups_sms(client):
    c, _ = client
    phone = "+919876543222"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    call_id = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{call_id}/answer", headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "2"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"text": "Sita"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"text": "Rampur"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "999001"}, headers=headers)
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers).json()
    assert step["step"] == "work"

    # Worker says they have no skill yet and want to learn -> three easy jobs first; 9 opens the 8 groups
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"text": "I want to learn, fresher"}, headers=headers).json()
    assert step["step"] == "work_youth"
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "9"}, headers=headers).json()
    assert step["step"] == "work_groups"

    # Press 9 -> sends 8-group SMS and ends call so user can check SMS and call back
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "9"}, headers=headers).json()
    assert step["ended"] is True
    assert "1800 1800" in step["prompt_text"]
    msgs = c.get(f"/api/phone/{phone}/messages", headers=headers).json()
    assert any("1 Construction" in m["body"] for m in msgs)

    # Call back -> resumes directly at work_groups
    call_id2 = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    resumed = c.post(f"/api/phone/calls/{call_id2}/answer", headers=headers).json()
    assert resumed["step"] == "work_groups"

    # Pick group 6 (Shop/Office) -> pick role 3 (Computer operator) -> work_more (1 continue) -> distance
    step = c.post(f"/api/phone/calls/{call_id2}/input", data={"digit": "6"}, headers=headers).json()
    assert step["step"] == "work_group_roles"
    step = c.post(f"/api/phone/calls/{call_id2}/input", data={"digit": "3"}, headers=headers).json()
    assert step["step"] == "work_role_confirm" and ("कंप्यूटर ऑपरेटर" in step["prompt_text"] or "Computer operator" in step["prompt_text"])
    step = c.post(f"/api/phone/calls/{call_id2}/input", data={"digit": "1"}, headers=headers).json()
    assert step["step"] == "work_more"
    step = c.post(f"/api/phone/calls/{call_id2}/input", data={"digit": "1"}, headers=headers).json()
    assert step["step"] == "distance"


def test_work_guidance_10th_pass_sends_sms_and_resumes(client):
    c, _ = client
    phone = "+919876543223"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    call_id = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{call_id}/answer", headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "2"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"text": "Aman"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"text": "Rampur"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "999001"}, headers=headers)
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers).json()
    assert step["step"] == "work"

    # Worker asks what they can do as 10th pass -> SMS of easy jobs AND stays on call with three easy choices
    step = c.post(
        f"/api/phone/calls/{call_id}/input",
        data={"text": "mai 10th pass hu mujhey btayo mai kya kya kaam kr skta hu"},
        headers=headers,
    ).json()
    assert step["ended"] is False
    assert step["step"] == "work_youth"
    msgs = c.get(f"/api/phone/{phone}/messages", headers=headers).json()
    assert any("Suitable jobs for you" in m["body"] and "1 " not in m["body"] for m in msgs)

    # Press 1 (shop, cashier or computer) -> work_more (1 continue) -> distance
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers).json()
    assert step["step"] == "work_role_confirm"
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers).json()
    assert step["step"] == "work_more"
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=headers).json()
    assert step["step"] == "distance"


def test_multi_locality_pincode_matches_krishna_nagar_110051():
    from app.services.ivr import _format_pin_label, _pincode_matches_address
    from app.models import Pincode

    pin_row = Pincode(pincode="110051", village="Ram Nagar", district="East Delhi", state="Delhi")
    assert _pincode_matches_address("Krishna Nagar, Delhi", pin_row) is True
    assert "Krishna Nagar" in _format_pin_label("110051", pin_row, "Krishna Nagar, Delhi")
    assert _pincode_matches_address("Mumbai", pin_row) is False
