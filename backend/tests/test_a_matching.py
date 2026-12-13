import datetime as dt

import pytest
from sqlalchemy import text

from app.services import matching, sms
from tests.a_support import client, db, signup_token  # noqa: F401
from tests.conftest import matching_query
from tests.test_a_jobs import JOB
from tests.test_a_submit import draft, make_admin, submit, verify

CALLS: list = []


@pytest.fixture()
def fake_sms(monkeypatch):
    """Stands in for B's send_sms: records the call and writes a `messages` row like the real one will."""
    CALLS.clear()
    fail_for: set = set()

    def fake(db, phone, template, lang, params, job_id=None, application_id=None):
        if phone in fail_for:
            raise RuntimeError("SMS provider down")
        CALLS.append({"phone": phone, "template": template, "lang": lang, "params": params, "job_id": job_id})
        return db.execute(text("INSERT INTO messages (phone,direction,sender,body,language,template,job_id) VALUES "
                               "(:p,'out','VM-KAAMLN-S',:b,:l,:t,:j) RETURNING id"),
                          {"p": phone, "b": f"{template} {params.get('job_code', '')}".strip(), "l": lang, "t": template, "j": job_id}).scalar_one()

    monkeypatch.setattr(sms, "send_sms", fake)
    fake.fail_for = fail_for
    return fake


def add_worker(test_db, phone, pin="999002", cats=("construction",), km=10, wage=300, adult=True, status="active", lang="hi-IN"):
    return test_db.execute(
        "INSERT INTO workers (phone,pincode,categories,max_km,min_daily_wage,is_adult,status,language) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id", (phone, pin, list(cats), km, wage, adult, status, lang)).fetchone()[0]


def seed_workers(test_db):
    return {
        "near": add_worker(test_db, "+919200000001", lang="en-IN"),
        "far": add_worker(test_db, "+919200000002", pin="999004"),
        "wrong_work": add_worker(test_db, "+919200000003", cats=("farm",)),
        "wants_more": add_worker(test_db, "+919200000004", wage=600),
        "minor": add_worker(test_db, "+919200000005", adult=False),
        "paused": add_worker(test_db, "+919200000006", status="paused"),
    }


def published_job(client, test_db, h, **ch):
    verify(test_db, "owner@test.example")
    jid = draft(client, h, **ch)
    r = submit(client, h, jid)
    assert r.status_code == 200 and r.json()["status"] == "published", r.text
    return jid, r.json()


def test_query_is_verbatim_from_the_contract():
    norm = lambda s: " ".join(s.split())
    assert norm(str(matching.MATCH_WORKERS_FOR_JOB)).replace(":job_id", ":job_id") == norm(matching_query())


def test_publishing_alerts_only_matching_workers_and_writes_rows(client, test_db, fake_sms):
    ws = seed_workers(test_db)
    h = signup_token(client)
    jid, res = published_job(client, test_db, h)
    assert res["alerts_sent"] == 1 and res["job"]["alerts_sent"] == 1
    alerts = test_db.execute("SELECT worker_id, distance_km, match_reason, response FROM job_alerts WHERE job_id=%s", (jid,)).fetchall()
    assert [a[0] for a in alerts] == [ws["near"]]
    assert 4 < float(alerts[0][1]) < 8 and alerts[0][3] is None
    assert alerts[0][2].endswith("construction work, pays ₹500 (you asked ₹300+)") and "km away" in alerts[0][2]
    msgs = test_db.execute("SELECT phone, template, language FROM messages WHERE job_id=%s", (jid,)).fetchall()
    assert msgs == [("+919200000001", "job_alert", "en-IN")]
    c = CALLS[0]
    assert c["template"] == "job_alert" and c["lang"] == "en-IN" and c["job_id"] == jid
    assert set(c["params"]) == {"job_code", "title", "wage", "hours", "days", "village", "km", "trust", "pay_unit", "monthly_salary", "job_length", "training_given", "pay", "trust_note"}
    assert c["params"]["village"] == "Rampur" and c["params"]["wage"] == 500
    ev = test_db.execute("SELECT agent, action FROM agent_events WHERE job_id=%s AND agent='matching' ORDER BY id", (jid,)).fetchall()
    assert ev == [("matching", "alert_sent"), ("matching", "job_matched")]


def test_alerting_twice_does_not_repeat(client, test_db, db, fake_sms):
    seed_workers(test_db)
    jid, _ = published_job(client, test_db, signup_token(client))
    assert matching.alert_job(db, jid) == 0
    assert test_db.execute("SELECT count(*) FROM job_alerts").fetchone()[0] == 1 and len(CALLS) == 1


def test_no_alerts_for_rejected_review_or_draft_jobs(client, test_db, fake_sms):
    seed_workers(test_db)
    h = signup_token(client)
    fee = submit(client, h, draft(client, h, description="Pay ₹500 fee to join")).json()
    review = submit(client, h, draft(client, h, description="Call 9876543210 to join.")).json()
    assert (fee["status"], fee["alerts_sent"], review["status"], review["alerts_sent"]) == ("rejected", 0, "in_review", 0)
    draft(client, h)
    assert test_db.execute("SELECT count(*) FROM job_alerts").fetchone()[0] == 0 and CALLS == []


def test_admin_approval_triggers_matching(client, test_db, fake_sms):
    seed_workers(test_db)
    emp = signup_token(client, "emp@test.example", "9876543210")
    adm = signup_token(client, "admin@test.example", "9876543211")
    make_admin(test_db, "admin@test.example")
    jid = draft(client, emp, description="Call 9876543210 to join the masons team.")
    assert submit(client, emp, jid).json()["status"] == "in_review"
    assert test_db.execute("SELECT count(*) FROM job_alerts").fetchone()[0] == 0
    client.post(f"/api/admin/jobs/{jid}/approve", headers=adm)
    assert test_db.execute("SELECT count(*) FROM job_alerts WHERE job_id=%s", (jid,)).fetchone()[0] == 1
    assert client.get(f"/api/employer/jobs/{jid}", headers=emp).json()["alerts_sent"] == 1


def test_stops_alerting_when_openings_are_filled(client, test_db, db, fake_sms):
    ws = seed_workers(test_db)
    h = signup_token(client)
    verify(test_db, "owner@test.example")
    jid = draft(client, h, openings=1)
    test_db.execute("UPDATE jobs SET status='published' WHERE id=%s", (jid,))
    hired = add_worker(test_db, "+919200000009")
    test_db.execute("INSERT INTO applications (job_id,worker_id,status,channel) VALUES (%s,%s,'hired','sms')", (jid, hired))
    assert matching.alert_job(db, jid) == 0 and CALLS == []
    assert test_db.execute("SELECT action FROM agent_events WHERE job_id=%s", (jid,)).fetchone()[0] == "alerting_stopped_openings_filled"
    assert ws  # workers existed but none were alerted


def test_one_failed_sms_does_not_block_the_others_and_can_retry(client, test_db, db, fake_sms):
    add_worker(test_db, "+919200000001"); add_worker(test_db, "+919200000007", pin="999001")
    fake_sms.fail_for.add("+919200000001")
    jid, res = published_job(client, test_db, signup_token(client))
    assert res["alerts_sent"] == 1
    assert [r[0] for r in test_db.execute("SELECT phone FROM messages").fetchall()] == ["+919200000007"]
    assert test_db.execute("SELECT count(*) FROM job_alerts").fetchone()[0] == 1     # failed one left no alert row
    fake_sms.fail_for.clear()
    assert matching.alert_job(db, jid) == 1                                           # retry reaches the one who failed


def test_alert_worker_after_registration_sends_up_to_three_nearest(client, test_db, db, fake_sms):
    h = signup_token(client)
    verify(test_db, "owner@test.example")
    for i, (pin, title) in enumerate([("999001", "Near job"), ("999002", "Mid job"), ("999003", "Far job"), ("999001", "Another near")]):
        jid = draft(client, h, title=title, pincode=pin, description=f"Help masons on site number {i} today.")
        test_db.execute("UPDATE jobs SET status='published', published_at=now() WHERE id=%s", (jid,))
    w = add_worker(test_db, "+919200000001", pin="999002", km=30)
    assert matching.alert_worker(db, w) == 3
    # All four jobs fall on the same days, so the three nearest come as one "pick one" SMS.
    assert [c["template"] for c in CALLS] == ["job_choice"]
    titles = [line.split(") ", 1)[1].split(",")[0] for line in CALLS[0]["params"]["lines"].split("\n")]
    assert sorted(titles) == ["Another near", "Mid job", "Near job"]
    assert test_db.execute("SELECT count(*) FROM job_alerts WHERE worker_id=%s", (w,)).fetchone()[0] == 3
    assert matching.alert_worker(db, w) == 1                      # the fourth job on the next call
    assert matching.alert_worker(db, w) == 0
    assert matching.alert_worker(db, 99999) == 0


def test_alert_worker_ignores_inactive_and_unmatched(client, test_db, db, fake_sms):
    h = signup_token(client)
    jid = draft(client, h)
    test_db.execute("UPDATE jobs SET status='published' WHERE id=%s", (jid,))
    for phone, kw in [("+919200000001", {"status": "registering"}), ("+919200000002", {"adult": False}),
                      ("+919200000003", {"cats": ("farm",)}), ("+919200000004", {"km": 1})]:
        assert matching.alert_worker(db, add_worker(test_db, phone, **kw)) == 0


def test_jobs_for_worker_lists_open_matches_nearest_first(client, test_db, db, fake_sms):
    h = signup_token(client)
    ids = {}
    for title, pin in [("Near", "999001"), ("Mid", "999002"), ("Far", "999003")]:
        ids[title] = draft(client, h, title=title, pincode=pin, description=f"Help masons at the {title} site today.")
        test_db.execute("UPDATE jobs SET status='published' WHERE id=%s", (ids[title],))
    w = add_worker(test_db, "+919200000001", pin="999001", km=30)
    got = matching.jobs_for_worker(db, w)
    assert [j["title"] for j in got] == ["Near", "Mid", "Far"] and got[0]["distance_km"] == 0
    assert {"job_id", "job_code", "title", "daily_wage", "village", "distance_km"} <= set(got[0])
    assert len(matching.jobs_for_worker(db, w, limit=2)) == 2
    matching.alert_worker(db, w)
    assert len(matching.jobs_for_worker(db, w)) == 3                 # already-alerted jobs still show
    test_db.execute("INSERT INTO applications (job_id,worker_id,channel) VALUES (%s,%s,'sms')", (ids["Near"], w))
    test_db.execute("UPDATE jobs SET status='closed' WHERE id=%s", (ids["Far"],))
    assert [j["title"] for j in matching.jobs_for_worker(db, w)] == ["Mid"]   # applied and closed ones are gone


def test_match_reason_sentence():
    assert matching.match_reason(5.5, "construction", 500, 300) == "5.5 km away, construction work, pays ₹500 (you asked ₹300+)"
    assert matching.match_reason(0, "farm", 350, 0) == "0.0 km away, farm work, pays ₹350"
