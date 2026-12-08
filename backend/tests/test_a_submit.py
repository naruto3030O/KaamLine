import datetime as dt

from tests.a_support import client, signup_token  # noqa: F401
from tests.test_a_jobs import JOB

EMP = "/api/employer"


def draft(client, h, **changes):
    r = client.post(f"{EMP}/jobs", json={**JOB, **changes}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def submit(client, h, job_id):
    return client.post(f"{EMP}/jobs/{job_id}/submit", headers=h)


def verify(test_db, email):
    test_db.execute("UPDATE employers SET verification='verified' WHERE email=%s", (email,))


def make_admin(test_db, email):
    test_db.execute("UPDATE employers SET role='admin', verification='verified' WHERE email=%s", (email,))


def test_fee_job_is_rejected_with_reasons(client):
    h = signup_token(client)
    jid = draft(client, h, title="Easy job", description="Pay ₹500 registration fee to join. WhatsApp me for work from home.")
    r = submit(client, h, jid)
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "rejected" and d["risk_score"] >= 60 and d["alerts_sent"] == 0
    assert any("pay money" in x for x in d["risk_reasons"]) and any("WhatsApp" in x for x in d["risk_reasons"])
    saved = client.get(f"{EMP}/jobs/{jid}", headers=h).json()
    assert saved["status"] == "rejected" and saved["risk_reasons"] == d["risk_reasons"] and saved["published_at"] is None


def test_clean_job_from_verified_employer_is_published(client, test_db):
    h = signup_token(client)
    verify(test_db, "owner@test.example")
    d = submit(client, h, draft(client, h)).json()
    assert d["status"] == "published" and d["risk_score"] == 0 and d["risk_reasons"] == []
    assert d["job"]["published_at"] is not None


def test_unverified_employer_clean_job_still_publishes_with_a_note(client):
    h = signup_token(client)
    d = submit(client, h, draft(client, h)).json()
    assert d["status"] == "published" and d["risk_score"] == 10 and "not verified" in d["risk_reasons"][0]


def test_borderline_job_goes_to_admin_review(client):
    h = signup_token(client)
    d = submit(client, h, draft(client, h, description="Call 9876543210 to join the masons team.")).json()
    assert d["status"] == "in_review" and d["risk_score"] == 40


def test_discriminatory_job_is_rejected(client):
    h = signup_token(client)
    d = submit(client, h, draft(client, h, description="Only male workers needed for this site work.")).json()
    assert d["status"] == "rejected" and d["risk_score"] == 100 and "Discriminatory" in d["risk_reasons"][0]


LONG = "Help our masons build a two-storey house near the temple road. Bricks, cement mixing and carrying."


def test_short_common_sentences_are_not_called_duplicates(client):
    a = signup_token(client, "a@test.example", "9876543210")
    b = signup_token(client, "b@test.example", "9876543211")
    assert submit(client, a, draft(client, a)).json()["risk_score"] == 10
    assert submit(client, b, draft(client, b)).json()["risk_score"] == 10     # JOB's short text: no duplicate penalty


def test_same_text_from_another_employer_is_flagged(client, test_db):
    a = signup_token(client, "a@test.example", "9876543210")
    b = signup_token(client, "b@test.example", "9876543211")
    a_draft = lambda: draft(client, a, description=LONG)
    assert submit(client, a, a_draft()).json()["risk_score"] == 10
    # an employer's own repeat post is not "another employer"
    assert submit(client, a, a_draft()).json()["risk_score"] == 10
    d = submit(client, b, draft(client, b, description=LONG)).json()
    assert d["risk_score"] == 35 and d["status"] == "in_review"
    assert any("same text" in x for x in d["risk_reasons"])


def test_cannot_submit_twice_or_someone_elses_job(client):
    a = signup_token(client, "a@test.example", "9876543210")
    b = signup_token(client, "b@test.example", "9876543211")
    jid = draft(client, a)
    assert submit(client, b, jid).status_code == 404
    assert submit(client, a, jid).status_code == 200
    r = submit(client, a, jid)
    assert r.status_code == 409 and r.json()["error"]["code"] == "JOB_NOT_DRAFT"


def test_submit_is_logged_as_agent_event(client, test_db):
    h = signup_token(client)
    jid = draft(client, h, description="Pay ₹500 fee to join")
    submit(client, h, jid)
    row = test_db.execute("SELECT agent, action, detail FROM agent_events WHERE job_id=%s", (jid,)).fetchone()
    assert row[0] == "listing_check" and row[1] == "reject" and row[2]["score"] >= 70
    assert {"rule": "money", "points": 70} in row[2]["signals"]


def test_submit_is_rate_limited(client):
    h = signup_token(client)
    ids = [draft(client, h) for _ in range(11)]
    codes = [submit(client, h, i).status_code for i in ids]
    assert codes[:10] == [200] * 10 and codes[10] == 429


# ------------------------------------------------------------------ admin review queue
def review_setup(client, test_db):
    emp = signup_token(client, "emp@test.example", "9876543210")
    adm = signup_token(client, "admin@test.example", "9876543211")
    make_admin(test_db, "admin@test.example")
    jid = draft(client, emp, description="Call 9876543210 to join the masons team.")
    assert submit(client, emp, jid).json()["status"] == "in_review"
    return emp, adm, jid


def test_review_queue_is_admin_only(client, test_db):
    emp, adm, jid = review_setup(client, test_db)
    assert client.get("/api/admin/review-queue", headers=emp).status_code == 403
    assert client.get("/api/admin/review-queue").status_code == 401
    q = client.get("/api/admin/review-queue", headers=adm).json()
    assert [j["id"] for j in q] == [jid] and q[0]["employer"]["business_name"] == "Test Works"
    assert q[0]["risk_reasons"] and q[0]["description"]


def test_admin_approve_publishes_and_empties_queue(client, test_db):
    emp, adm, jid = review_setup(client, test_db)
    r = client.post(f"/api/admin/jobs/{jid}/approve", headers=adm)
    assert r.status_code == 200 and r.json()["status"] == "published" and r.json()["published_at"]
    assert client.get("/api/admin/review-queue", headers=adm).json() == []
    assert client.get(f"{EMP}/jobs/{jid}", headers=emp).json()["status"] == "published"
    r = client.post(f"/api/admin/jobs/{jid}/approve", headers=adm)
    assert r.status_code == 409 and r.json()["error"]["code"] == "JOB_NOT_IN_REVIEW"


def test_admin_reject_records_reason(client, test_db):
    emp, adm, jid = review_setup(client, test_db)
    r = client.post(f"/api/admin/jobs/{jid}/reject", json={"reason": "Phone number in text"}, headers=adm)
    assert r.json()["status"] == "rejected" and r.json()["risk_reasons"][-1].endswith("Phone number in text")
    actions = [a[0] for a in test_db.execute("SELECT action FROM agent_events WHERE job_id=%s ORDER BY id", (jid,)).fetchall()]
    assert actions == ["review", "admin_rejected"]


def test_employer_cannot_approve_own_job(client, test_db):
    emp, adm, jid = review_setup(client, test_db)
    assert client.post(f"/api/admin/jobs/{jid}/approve", headers=emp).status_code == 403
    assert client.get(f"{EMP}/jobs/{jid}", headers=emp).json()["status"] == "in_review"


def test_draft_and_published_jobs_cannot_go_through_review_actions(client, test_db):
    emp, adm, _ = review_setup(client, test_db)
    d = draft(client, emp)
    assert client.post(f"/api/admin/jobs/{d}/approve", headers=adm).status_code == 409
    assert client.post("/api/admin/jobs/99999/approve", headers=adm).status_code == 404
