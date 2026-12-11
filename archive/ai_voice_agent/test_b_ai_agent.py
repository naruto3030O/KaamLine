"""Tests for conversational AI Voice Agent (Groq 120B + Sarvam TTS + PostgreSQL matching)."""
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import Application, ConsentLog, Employer, Job, Message, Worker
from app.services import ai_agent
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


def test_ai_agent_ramesh_conversation_and_db_apply(client, monkeypatch):
    c, SessionTesting = client
    phone = "+919876543299"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    # Seed a published factory job in DB
    with SessionTesting() as db:
        emp = Employer(
            business_name="QuickKart Logistics Hub",
            contact_name="Manager",
            email="qk@demo.example",
            phone="+919800009999",
            password_hash="x",
            verification="verified",
        )
        db.add(emp)
        db.flush()
        db.add(
            Job(
                employer_id=emp.id,
                job_code="7701",
                title="Warehouse Packing Helper",
                category="factory",
                description="Warehouse packing. Paid weekly.",
                daily_wage=520,
                pay_cycle="weekly",
                hours_per_day=8,
                days_per_week=6,
                start_date=date.today(),
                openings=5,
                pincode="999001",
                benefits=["tea", "snacks"],
                status="published",
            )
        )
        db.commit()

    turns = iter(
        [
            {
                "reply": "Badhiya Ramesh ji. Kya umar 18+ hai aur kaunsa kaam chahiye?",
                "language": "hi-IN",
                "updates": {"name": "Ramesh", "address_text": "Krishna Nagar, Delhi"},
                "action": "none",
            },
            {
                "reply": "Kitni door ja sakte hain aur kam se kam daily mazdoori?",
                "language": "hi-IN",
                "updates": {"is_adult": True, "categories": ["factory"]},
                "action": "none",
            },
            {
                "reply": "QuickKart Logistics Hub mein Rs 520/day ka kaam mila hai. Apply kar dun?",
                "language": "hi-IN",
                "updates": {"max_km": 10, "min_daily_wage": 500},
                "action": "search_jobs",
            },
            {
                "reply": "Done Ramesh ji! Application submit ho gayi. Ek secret safety word bataiye.",
                "language": "hi-IN",
                "updates": {},
                "action": "apply_job",
            },
            {
                "reply": "Aapka safety word Sher save ho gaya. Namaste!",
                "language": "hi-IN",
                "updates": {"safety_word": "Sher"},
                "action": "finish_call",
            },
        ]
    )

    monkeypatch.setattr(ai_agent, "_call_groq_json", lambda msgs: next(turns))
    monkeypatch.setattr("app.services.sarvam.tts", lambda *a, **kw: "/api/phone/audio/mock")

    res = c.post(
        "/api/phone/calls",
        json={"from": phone, "to": settings.KAAMLINE_NUMBER, "mode": "ai"},
        headers=headers,
    ).json()
    assert res["behaviour"] == "callback"
    cid = res["call_id"]

    lang_step = c.post(f"/api/phone/calls/{cid}/answer", headers=headers).json()
    assert lang_step["step"] == "language"

    welcome = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert welcome["step"] == "ai_chat"
    assert "स्वागत" in welcome["prompt_text"]

    for msg in [
        "Mera naam Ramesh hai. Krishna Nagar, Delhi",
        "Haan 26 saal, factory packing",
        "10 km, 500 rupaye",
        "Haan apply kar do",
        "Sher rakh do",
    ]:
        step = c.post(f"/api/phone/calls/{cid}/input", data={"text": msg}, headers=headers).json()

    assert step["ended"] is True

    with SessionTesting() as db:
        w = db.scalar(select(Worker).where(Worker.phone == phone))
        assert w is not None
        assert w.status == "active"
        assert w.name == "Ramesh"
        assert w.safety_word == "Sher"
        assert w.categories == ["factory"]

        app_row = db.scalar(select(Application).where(Application.worker_id == w.id))
        assert app_row is not None
        assert app_row.status == "applied"

        consent = db.scalar(
            select(ConsentLog).where(ConsentLog.worker_id == w.id, ConsentLog.purpose == "share_with_employer")
        )
        assert consent is not None

        sms_applied = db.scalar(select(Message).where(Message.phone == phone, Message.template == "applied"))
        assert sms_applied is not None
