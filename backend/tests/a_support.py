import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.routers.employer.ratelimit import login_limiter, signup_limiter, submit_limiter
from tests.conftest import TEST_DB

SIGNUP = {"business_name": "Test Works", "contact_name": "Tara", "phone": "98765 43210",
          "email": "Tara@Test.Example", "password": "password123", "udyam_or_gst": ""}


@pytest.fixture()
def client(test_db):
    test_db.execute("TRUNCATE employers, workers RESTART IDENTITY CASCADE")
    engine = create_engine(make_url(settings.DATABASE_URL).set(database=TEST_DB))
    Session = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    # Never call the real Sarvam API from tests, even when SARVAM_API_KEY is set in .env
    from app.services import listing_check
    real_provider = listing_check.llm_provider
    listing_check.llm_provider = lambda: None
    login_limiter.reset(); signup_limiter.reset(); submit_limiter.reset()
    yield TestClient(app)
    app.dependency_overrides.clear()
    listing_check.llm_provider = real_provider
    engine.dispose()




def signup_token(client, email="owner@test.example", phone="9876543210"):
    r = client.post("/api/employer/signup", json={**SIGNUP, "email": email, "phone": phone})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


import pytest as _pytest  # noqa: E402


@_pytest.fixture()
def db(test_db):
    """A SQLAlchemy session on the throwaway test database."""
    engine = create_engine(make_url(settings.DATABASE_URL).set(database=TEST_DB))
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    yield s
    s.close()
    engine.dispose()
