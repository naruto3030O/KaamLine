import re

import pytest

from app.core.config import settings
from app.services import complaints
from tests.a_support import client, db, signup_token  # noqa: F401
from tests.test_a_matching import add_worker, fake_sms  # noqa: F401
from tests.test_a_submit import draft, make_admin, submit, verify

ADM = "/api/admin"


@pytest.fixture()
def admin(client, test_db):
    h = signup_token(client, "admin@test.example", "9876543299")
    make_admin(test_db, "admin@test.example")
    return h


@pytest.fixture()
def emp(client, test_db):
    h = signup_token(client)
    verify(test_db, "owner@test.example")
    return h


def metrics(client, admin):
    r = client.get(f"{ADM}/metrics", headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def hire_row(test_db, jid, phone, hired_days_ago, published_days_ago, status="hired", ended_after_days=None):
    w = add_worker(test_db, phone, pin="999001")
    test_db.execute("UPDATE jobs SET published_at = now() - make_interval(days => %s) WHERE id=%s", (published_days_ago, jid))
    ended = None if ended_after_days is None else f"now() - make_interval(days => {hired_days_ago}) + make_interval(days => {ended_after_days})"
    return test_db.execute(
        f"INSERT INTO applications (job_id,worker_id,status,channel,hired_at,ended_at) VALUES "
        f"(%s,%s,%s,'sms', now() - make_interval(days => %s), {ended or 'NULL'}) RETURNING id",
        (jid, w, status, hired_days_ago)).fetchone()[0]


# ---------------------------------------------------------------- metrics
def test_empty_database_says_not_enough_data_instead_of_inventing_numbers(client, admin):
    h = metrics(client, admin)["headline"]
    for key in ("median_days_to_hire", "retention_3_months_pct", "full_pay_pct"):
        assert h[key]["value"] is None and h[key]["note"].startswith("Not enough data yet"), key
    assert h["fake_listings_blocked"]["value"] == 0


def test_median_days_from_publish_to_hire(client, test_db, admin, emp):
    jid = draft(client, emp)
    test_db.execute("UPDATE jobs SET status='published' WHERE id=%s", (jid,))
    hire_row(test_db, jid, "+919200000001", hired_days_ago=8, published_days_ago=10)   # 2 days
    hire_row(test_db, jid, "+919200000002", hired_days_ago=6, published_days_ago=10)   # 4 days
    hire_row(test_db, jid, "+919200000003", hired_days_ago=1, published_days_ago=10)   # 9 days
    m = metrics(client, admin)["headline"]["median_days_to_hire"]
    assert m["value"] == 4.0 and m["n"] == 3


def test_retention_needs_five_hires_that_are_three_months_old(client, test_db, admin, emp):
    jid = draft(client, emp)
    for i in range(4):
        hire_row(test_db, jid, f"+91920000001{i}", hired_days_ago=120, published_days_ago=130)
    hire_row(test_db, jid, "+919200000020", hired_days_ago=10, published_days_ago=130)          # too recent to count
    r = metrics(client, admin)["headline"]["retention_3_months_pct"]
    assert r["value"] is None and r["n"] == 4 and "need at least 5" in r["note"]
    hire_row(test_db, jid, "+919200000021", hired_days_ago=100, published_days_ago=130, status="left_early", ended_after_days=30)
    r = metrics(client, admin)["headline"]["retention_3_months_pct"]
    assert r["value"] == 80 and r["n"] == 5                                                         # 4 of 5 stayed


def test_left_early_after_three_months_still_counts_as_retained(client, test_db, admin, emp):
    jid = draft(client, emp)
    for i in range(5):
        hire_row(test_db, jid, f"+91920000003{i}", hired_days_ago=200, published_days_ago=210, status="left_early", ended_after_days=120)
    assert metrics(client, admin)["headline"]["retention_3_months_pct"]["value"] == 100


def test_fake_listings_blocked_counts_check_and_admin_rejections(client, test_db, admin, emp):
    submit(client, emp, draft(client, emp, description="Pay ₹500 registration fee to join today."))
    review = draft(client, emp, description="Call 9876543210 to join the masons team.")
    submit(client, emp, review)
    client.post(f"{ADM}/jobs/{review}/reject", headers=admin)
    submit(client, emp, draft(client, emp))                                      # a clean one: not counted
    m = metrics(client, admin)
    assert m["headline"]["fake_listings_blocked"]["value"] == 2
    assert "1 blocked by the listing check, 1 rejected by an admin" in m["headline"]["fake_listings_blocked"]["note"]
    assert m["listing_check_decisions"] == {"publish": 1, "review": 1, "reject": 1}


def test_jobs_rejected_only_because_of_suspension_are_not_fake(client, test_db, db, admin, emp):
    review = draft(client, emp, description="Call 9876543210 to join the masons team.")
    submit(client, emp, review)
    emp_id = test_db.execute("SELECT id FROM employers WHERE email='owner@test.example'").fetchone()[0]
    client.post(f"{ADM}/employers/{emp_id}/suspend", headers=admin)
    assert test_db.execute("SELECT status FROM jobs WHERE id=%s", (review,)).fetchone()[0] == "rejected"
    assert metrics(client, admin)["headline"]["fake_listings_blocked"]["value"] == 0


def test_full_pay_share_uses_only_pay_answers(client, test_db, db, admin, emp):
    jid = draft(client, emp, openings=10)
    test_db.execute("UPDATE jobs SET status='published' WHERE id=%s", (jid,))
    apps = [hire_row(test_db, jid, f"+91920000004{i}", 5, 10, status="completed") for i in range(6)]
    for a, outcome in zip(apps, ["all_good", "all_good", "all_good", "paid_less", "unsafe", "left"]):
        complaints.record_outcome(db, a, "job_end", outcome, None)
    m = metrics(client, admin)["headline"]["full_pay_pct"]
    assert m["value"] == 75 and m["n"] == 4                                      # unsafe and left say nothing about pay


def test_counts_and_demo_flag(client, test_db, admin, emp, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    m = metrics(client, admin)
    assert m["demo_data"] is False and m["counts"]["employers"] == 1
    test_db.execute("UPDATE employers SET email='shop@demo.example' WHERE email='owner@test.example'")
    assert metrics(client, admin)["demo_data"] is True                          # seeded demo rows are labelled
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    assert metrics(client, admin)["demo_data"] is True


def test_admin_only(client, admin, emp):
    for path in ("/metrics", "/agent-events", "/fraud-reports", "/employers", "/workers?q=ab"):
        assert client.get(ADM + path, headers=emp).status_code == 403, path
        assert client.get(ADM + path).status_code == 401, path


# ---------------------------------------------------------------- live agent feed
def test_feed_polling_returns_only_newer_events_in_order(client, test_db, admin, emp, fake_sms):
    add_worker(test_db, "+919200000001", pin="999002")
    submit(client, emp, draft(client, emp))
    first = client.get(f"{ADM}/agent-events", headers=admin).json()
    assert [e["agent"] for e in first] == ["listing_check", "matching", "matching"]
    assert first[0]["summary"].startswith("Listing check passed job ") and "(risk 0)" in first[0]["summary"]
    assert "km away" in first[1]["summary"]
    last = first[-1]["id"]
    assert client.get(f"{ADM}/agent-events", params={"after": last}, headers=admin).json() == []
    submit(client, emp, draft(client, emp, description="Pay ₹500 fee to join"))
    newer = client.get(f"{ADM}/agent-events", params={"after": last}, headers=admin).json()
    assert [e["action"] for e in newer] == ["reject"] and "blocked" in newer[0]["summary"]
    assert all(a["id"] < b["id"] for a, b in zip(first + newer, (first + newer)[1:]))


def test_feed_never_shows_phone_numbers(client, test_db, admin, emp, fake_sms):
    test_db.execute("INSERT INTO workers (phone,name,pincode,categories,is_adult,status) VALUES "
                    "('+919200000001','Asha Kumari','999002','{construction}',true,'active')")
    submit(client, emp, draft(client, emp))
    feed = client.get(f"{ADM}/agent-events", headers=admin).json()
    text_all = str(feed)
    assert "Asha" in text_all and "Kumari" not in text_all                     # first name only
    assert not re.search(r"\+?91\d{10}|\b[6-9]\d{9}\b", text_all)


def test_feed_limit_and_unknown_events(client, test_db, admin):
    for i in range(5):
        test_db.execute("INSERT INTO agent_events (agent, action) VALUES ('fraud_shield', %s)", (f"made_up_{i}",))
    feed = client.get(f"{ADM}/agent-events", params={"limit": 3}, headers=admin).json()
    assert [e["summary"] for e in feed] == ["Fraud shield: made up 2.", "Fraud shield: made up 3.", "Fraud shield: made up 4."]
    assert client.get(f"{ADM}/agent-events", params={"limit": 0}, headers=admin).status_code == 422


# ---------------------------------------------------------------- fraud reports, employers, workers
def test_fraud_reports_group_by_number(client, test_db, admin):
    a, b = add_worker(test_db, "+919200000001"), add_worker(test_db, "+919200000002")
    for w, num in ((a, "+918000000001"), (b, "+918000000001"), (a, "+918000000002")):
        test_db.execute("INSERT INTO fraud_reports (worker_id, suspect_number, note) VALUES (%s,%s,'asked for money')", (w, num))
    rows = client.get(f"{ADM}/fraud-reports", headers=admin).json()
    assert len(rows) == 3
    assert {r["suspect_number"]: r["reports_for_number"] for r in rows} == {"+918000000001": 2, "+918000000002": 1}


def test_employer_list_for_verification(client, test_db, admin, emp):
    signup_token(client, "pending@test.example", "9876543288")
    rows = client.get(f"{ADM}/employers", headers=admin).json()
    assert {r["email"] for r in rows} == {"owner@test.example", "pending@test.example"}           # admins not listed
    pending = client.get(f"{ADM}/employers", params={"verification": "pending"}, headers=admin).json()
    assert [r["email"] for r in pending] == ["pending@test.example"]
    r = client.post(f"{ADM}/employers/{pending[0]['id']}/verify", headers=admin).json()
    assert r["verification"] == "verified" and r["trust_score"] == 70
    assert client.get(f"{ADM}/employers", params={"verification": "pending"}, headers=admin).json() == []


def test_worker_search_and_iti_badge(client, test_db, db, admin, emp, fake_sms):
    test_db.execute("INSERT INTO workers (phone,name,pincode,categories,is_adult,status) VALUES "
                    "('+919200000077','Farhan Ali','999001','{construction}',true,'active')")
    assert client.get(f"{ADM}/workers", params={"q": "a"}, headers=admin).json() == []            # too short
    by_name = client.get(f"{ADM}/workers", params={"q": "farh"}, headers=admin).json()
    by_phone = client.get(f"{ADM}/workers", params={"q": "0077"}, headers=admin).json()
    assert [w["name"] for w in by_name] == [w["name"] for w in by_phone] == ["Farhan Ali"]
    assert client.get(f"{ADM}/workers", params={"q": "%%"}, headers=admin).json() == []
    wid = by_name[0]["id"]
    assert client.post(f"{ADM}/workers/{wid}/iti-verify", headers=admin).json()["iti_verified"] is True
    # the badge reaches the employer's applicant list
    jid = draft(client, emp)
    submit(client, emp, jid)
    from app.services import applications
    applications.apply(db, wid, jid, "sms")
    rows = client.get("/api/employer/applications", headers=emp).json()
    assert rows[0]["iti_verified"] is True
    assert client.post(f"{ADM}/workers/{wid}/iti-verify", json={"verified": False}, headers=admin).json()["iti_verified"] is False
    assert client.post(f"{ADM}/workers/99999/iti-verify", headers=admin).status_code == 404
