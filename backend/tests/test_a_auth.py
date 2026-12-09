from tests.a_support import SIGNUP, client  # noqa: F401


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


# ---- AUTH-01: bcrypt cannot hash more than 72 bytes; that used to crash signup with a 500 ----
def test_overlong_passwords_are_refused_cleanly(client):
    for pw in ("a" * 65, "a" * 100, "पासवर्ड" * 4):          # the Hindi one is 28 characters but 84 bytes
        r = client.post("/api/employer/signup", json={**SIGNUP, "password": pw})
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION", pw
    assert client.post("/api/employer/signup", json={**SIGNUP, "password": "a" * 64}).status_code == 200
    r = client.post("/api/employer/login", json={"email": SIGNUP["email"], "password": "b" * 200})
    assert r.status_code == 401 and r.json()["error"]["code"] == "INVALID_CREDENTIALS"


# ---- SEC-01: the business name goes into worker SMS, so it cannot carry scam text ----
def test_business_name_cannot_carry_contact_details_or_fees(client):
    for name in ("Call 9876543210 Builders", "www.fastjobs.com", "Pay Rs 500 fee Works"):
        r = client.post("/api/employer/signup", json={**SIGNUP, "business_name": name})
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION", name
