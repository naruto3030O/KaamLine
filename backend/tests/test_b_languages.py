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


def test_ivr_language_star_menu_punjabi(client):
    c, SessionTesting = client
    phone = "+919876540801"
    headers = {"X-Sim-Key": settings.SIMULATOR_KEY}

    cid = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=headers).json()["call_id"]
    c.post(f"/api/phone/calls/{cid}/answer", headers=headers)

    # Press * -> language_more -> 1 (pa-IN)
    s_more = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "*"}, headers=headers).json()
    assert s_more["step"] == "language_more"

    s_consent = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "1"}, headers=headers).json()
    assert s_consent["step"] == "consent"

    with SessionTesting() as db:
        w = db.scalar(select(Worker).where(Worker.phone == phone))
        assert w is not None
        assert w.language == "pa-IN"
