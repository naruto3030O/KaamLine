import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.routers.employer.ratelimit import login_limiter, signup_limiter
from tests.conftest import TEST_DB

SIGNUP = {"business_name": "Test Works", "contact_name": "Tara", "phone": "98765 43210",
          "email": "Tara@Test.Example", "password": "password123", "udyam_or_gst": ""}


@pytest.fixture()
def client(test_db):
    test_db.execute("TRUNCATE employers RESTART IDENTITY CASCADE")
    engine = create_engine(make_url(settings.DATABASE_URL).set(database=TEST_DB))
    Session = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    login_limiter.reset(); signup_limiter.reset()
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


def test_signup_login_me_flow(client):
    r = client.post("/api/employer/signup", json=SIGNUP)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["employer"]["phone"] == "+919876543210"           # normalised
    assert d["employer"]["email"] == "tara@test.example"       # lower-cased
    assert d["employer"]["role"] == "employer" and d["employer"]["verification"] == "pending"
    assert d["employer"]["trust_score"] == 50
    assert "password_hash" not in d["employer"]

    r = client.post("/api/employer/login", json={"email": "TARA@test.example", "password": "password123"})
    assert r.status_code == 200
    token = r.json()["token"]
    me = client.get("/api/employer/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["business_name"] == "Test Works"


def test_password_is_hashed_in_db(client, test_db):
    client.post("/api/employer/signup", json=SIGNUP)
    h = test_db.execute("SELECT password_hash FROM employers").fetchone()[0]
    assert h.startswith("$2") and "password123" not in h


def test_duplicate_and_validation_errors(client):
    client.post("/api/employer/signup", json=SIGNUP)
    r = client.post("/api/employer/signup", json={**SIGNUP, "phone": "9123456789"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "EMAIL_TAKEN"
    r = client.post("/api/employer/signup", json={**SIGNUP, "email": "other@test.example"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "PHONE_TAKEN"
    for bad in ({"phone": "12345"}, {"email": "nope"}, {"password": "short"}, {"business_name": " "}):
        r = client.post("/api/employer/signup", json={**SIGNUP, "email": "x@test.example", "phone": "9000011111", **bad})
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION", bad


def test_wrong_password_and_unknown_email_look_the_same(client):
    client.post("/api/employer/signup", json=SIGNUP)
    a = client.post("/api/employer/login", json={"email": "tara@test.example", "password": "wrongwrong"})
    b = client.post("/api/employer/login", json={"email": "nobody@test.example", "password": "wrongwrong"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_me_requires_valid_token(client):
    assert client.get("/api/employer/me").status_code == 401
    r = client.get("/api/employer/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"


def test_login_is_rate_limited(client):
    codes = [client.post("/api/employer/login", json={"email": "a@b.co", "password": "xxxxxxxx"}).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10 and codes[10:] == [429, 429]


def test_signup_cannot_make_admin(client):
    r = client.post("/api/employer/signup", json={**SIGNUP, "role": "admin", "verification": "verified"})
    assert r.json()["employer"]["role"] == "employer" and r.json()["employer"]["verification"] == "pending"
