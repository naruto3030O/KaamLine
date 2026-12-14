"""Tests for upgraded government schemes (state matching, 11 languages, NLU eligibility, menu option 7, SMS reply, AI find_schemes)."""
import json
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

import pytest

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import Message, Worker
from app.services import ai_agent, nlu, pincode_places, schemes
from app.services.templates import render_template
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


def test_scheme_info_renders_all_11_languages():
    langs = ["en-IN", "hi-IN", "bn-IN", "ta-IN", "te-IN", "kn-IN", "ml-IN", "mr-IN", "gu-IN", "pa-IN", "od-IN"]
    for lang in langs:
        txt = render_template(
            "scheme_info",
            lang,
            {
                "scheme": "PM Vishwakarma",
                "summary": "Toolkit support",
                "eligibility_note": "",
                "where": "CSC",
            },
        )
        assert "PM Vishwakarma" in txt
        assert "CSC" in txt


def test_state_matching_for_delhi_worker(client):
    _, SessionTesting = client
    with SessionTesting() as db:
        assert pincode_places.ensure_pincode(db, "110051") is True
        w = Worker(
            phone="+919100020001",
            name="Delhi Mason",
            address_text="Krishna Nagar, Delhi",
            pincode="110051",
            language="hi-IN",
            categories=["construction"],
            is_adult=True,
            status="active",
        )
        db.add(w)
        db.flush()
        ids = [s["id"] for s in schemes.for_worker(db, w)]
        assert "delhi_bocw_card" in ids
        assert "bihar_kushal_yuva" not in ids
        db.rollback()


def test_menu_option_7_evaluates_eligibility_and_sends_cyber_cafe_sms(client, monkeypatch):
    c, SessionTesting = client
    phone = "+919100020002"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    # Mock LLM eligibility evaluation (no network) highlighting non-obvious farmland condition only
    monkeypatch.setattr(
        nlu,
        "_llm_generate",
        lambda prompt, *, json_mode=False, timeout=7.0: json.dumps(
            {
                "schemes": [
                    {
                        "id": "pm_kisan",
                        "fit": "check_condition",
                        "condition_note": "केवल तभी लागू है जब खेती की ज़मीन आपके या परिवार के नाम हो।",
                        "pitch": "पीएम-किसान में साल के ₹6,000 मिलते हैं, लेकिन इसके लिए परिवार के नाम खेती की ज़मीन होना ज़रूरी है। पास के साइबर कैफ़े या CSC से आवेदन कर सकते हैं।",
                    },
                    {
                        "id": "mgnrega",
                        "fit": "likely",
                        "condition_note": "ग्रामीण क्षेत्र के वयस्क निवासी के लिए।",
                        "pitch": "मनरेगा में साल में 100 दिन का काम मिलता है। ग्राम पंचायत या साइबर कैफ़े से जुड़ सकते हैं।",
                    },
                ]
            }
        ),
    )

    with SessionTesting() as db:
        w = Worker(
            phone=phone,
            name="Kisan Worker",
            address_text="Rampur",
            pincode="999001",
            language="hi-IN",
            categories=["farm"],
            is_adult=True,
            status="active",
        )
        db.add(w)
        db.commit()

    cid = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    menu = c.post(f"/api/phone/calls/{cid}/answer", headers=headers).json()
    assert "7" in menu["prompt_text"]

    s1 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "7"}, headers=headers).json()
    assert s1["step"] == "menu_schemes"
    assert "ज़मीन" in s1["prompt_text"]
    assert "SMS" in s1["prompt_text"]
    assert "आधार" not in s1["prompt_text"]
    assert "https://" not in s1["prompt_text"]

    s2 = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert s2["step"] == "menu_schemes"
    assert "मनरेगा" in s2["prompt_text"]

    with SessionTesting() as db:
        sent_sms = db.scalars(select(Message).where(Message.phone == phone, Message.template == "scheme_info")).all()
        assert len(sent_sms) >= 2

    # Replying "1" to scheme_info SMS sends next scheme cleanly
    r_sms = c.post(f"/api/phone/{phone}/messages", json={"body": "1"}, headers=headers)
    assert r_sms.status_code == 200
    assert r_sms.json()["reply"]["template"] == "scheme_info"


def test_ai_agent_find_schemes_action(client, monkeypatch):
    c, SessionTesting = client
    phone = "+919100020003"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    turns = iter([
        {
            "reply": "जी बता रहा हूँ।",
            "language": "en-IN",
            "updates": {"name": "Amit", "address_text": "Rampur", "is_adult": True, "categories": ["construction"]},
            "action": "find_schemes",
        }
    ])
    monkeypatch.setattr(ai_agent, "_call_groq_json", lambda msgs: next(turns))
    monkeypatch.setattr(nlu, "_llm_generate", lambda *a, **kw: "")

    cid = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER, "mode": "ai"}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{cid}/answer", headers=headers)
    c.post(f"/api/phone/calls/{cid}/input", data={"digit": "2"}, headers=headers)
    res = c.post(f"/api/phone/calls/{cid}/input", data={"text": "Tell me government schemes for construction workers"}, headers=headers).json()
    assert "PM Vishwakarma" in res["prompt_text"]
    assert "https://" not in res["prompt_text"]
    assert "SMS" in res["prompt_text"]

    with SessionTesting() as db:
        sms_row = db.scalar(select(Message).where(Message.phone == phone, Message.template == "scheme_info"))
        assert sms_row is not None and "pmvishwakarma.gov.in" in sms_row.body
