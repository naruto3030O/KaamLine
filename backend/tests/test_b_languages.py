"""Milestone B8: All 11 contract languages in templates and IVR language menu."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import Worker
from app.services.templates import render_template
from tests.conftest import TEST_DB

CONTRACT_LANGS = [
    "hi-IN",
    "en-IN",
    "bn-IN",
    "ta-IN",
    "te-IN",
    "kn-IN",
    "ml-IN",
    "mr-IN",
    "gu-IN",
    "pa-IN",
    "od-IN",
]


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


def test_all_11_languages_registered_template():
    for lang in CONTRACT_LANGS:
        msg = render_template("registered", lang, {"name": "Asha"})
        assert "Asha" in msg
        assert "9" in msg


def test_ivr_language_menu_has_four_choices_in_their_own_language(client):
    """2026-12-14: no "*" for more; 1 Hindi, 2 English, 3 Punjabi, 4 Kannada, each said in its own language."""
    c, SessionTesting = client
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}
    for phone, key, lang in (("+919876540801", "3", "pa-IN"), ("+919876540802", "4", "kn-IN")):
        cid = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
        first = c.post(f"/api/phone/calls/{cid}/answer", headers=headers).json()
        assert first["step"] == "language"
        for text in ("हिंदी के लिए 1", "For English, press 2", "ਪੰਜਾਬੀ ਲਈ 3", "ಕನ್ನಡಕ್ಕಾಗಿ 4"):
            assert text in first["prompt_text"]
        assert "*" not in first["prompt_text"]
        again = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "7"}, headers=headers).json()
        assert again["step"] == "language"  # a key that is not on the menu repeats it
        s_consent = c.post(f"/api/phone/calls/{cid}/input", data={"digit": key}, headers=headers).json()
        assert s_consent["step"] == "consent"
        with SessionTesting() as db:
            assert db.scalar(select(Worker).where(Worker.phone == phone)).language == lang
