import pytest
from sqlalchemy import text

from app.core.auth import ApiError
from app.models import Employer
from app.services import complaints
from tests.a_support import client, db, signup_token  # noqa: F401
from tests.test_a_matching import add_worker
from tests.test_a_submit import draft, make_admin, submit, verify

EMP = "/api/employer"
ADM = "/api/admin"


@pytest.fixture()
def world(client, test_db, db):
    """A verified employer with a published job and 3 workers who each have a finished (completed) application."""
    h = signup_token(client)
    verify(test_db, "owner@test.example")
    jid = draft(client, h, openings=5)
    assert submit(client, h, jid).json()["status"] == "published"
    workers, apps = [], []
    for i in range(3):
        w = add_worker(test_db, f"+91920000000{i + 1}", pin="999001")
        a = test_db.execute("INSERT INTO applications (job_id,worker_id,status,channel) VALUES (%s,%s,'completed','sms') RETURNING id",
                            (jid, w)).fetchone()[0]
        workers.append(w); apps.append(a)
    admin = signup_token(client, "admin@test.example", "9876543299")
    make_admin(test_db, "admin@test.example")
    emp_id = test_db.execute("SELECT id FROM employers WHERE email='owner@test.example'").fetchone()[0]
    return type("W", (), dict(h=h, admin=admin, jid=jid, workers=workers, apps=apps, emp_id=emp_id))


def employer(db, world) -> Employer:
    db.expire_all()
    return db.get(Employer, world.emp_id)


def trust(test_db, world):
    return test_db.execute("SELECT trust_score FROM employers WHERE id=%s", (world.emp_id,)).fetchone()[0]


def status(test_db, world):
    return test_db.execute("SELECT verification FROM employers WHERE id=%s", (world.emp_id,)).fetchone()[0]


# ---------------------------------------------------------------- trust score
def test_trust_score_starts_at_60_and_verified_adds_20(client, test_db, db, world):
    assert complaints.compute_trust(db, employer(db, world)) == 80
    test_db.execute("UPDATE employers SET verification='pending' WHERE id=%s", (world.emp_id,))
    assert complaints.compute_trust(db, employer(db, world)) == 60


@pytest.mark.parametrize("outcome,delta", [("paid_less", -10), ("unsafe", -10), ("not_paid", -20), ("other", 0), ("all_good", 0), ("left", 0)])
def test_each_outcome_moves_the_score(db, test_db, world, outcome, delta):
    complaints.record_outcome(db, world.apps[0], "day3", outcome, "note")
    assert trust(test_db, world) == 80 + delta


def test_asked_money_complaint_costs_20(db, test_db, world):
    assert complaints.file_complaint(db, world.apps[0], "asked_money", "asked for ₹500 deposit") is not None
    assert trust(test_db, world) == 60


def test_job_completed_all_good_adds_5_each_only_for_job_end(db, test_db, world):
    complaints.record_outcome(db, world.apps[0], "job_end", "all_good", None)
    assert trust(test_db, world) == 85
    complaints.record_outcome(db, world.apps[1], "job_end", "all_good", None)
    assert trust(test_db, world) == 90
    complaints.record_outcome(db, world.apps[2], "day3", "all_good", None)           # a day-3 "all good" is not a finished job
    assert trust(test_db, world) == 90


def test_score_never_goes_below_0(db, test_db, world):
    test_db.execute("UPDATE employers SET verification='pending' WHERE id=%s", (world.emp_id,))
    for a in world.apps:
        test_db.execute("INSERT INTO complaints (application_id,kind) VALUES (%s,'not_paid')", (a,))
    assert complaints.compute_trust(db, employer(db, world)) == 0                    # 60 - 60 = 0 (never negative)


def test_score_never_goes_above_100(db, test_db, world):
    for i in range(8):                                                               # 80 + 8 x 5 = 120 before clamping
        w = add_worker(test_db, f"+91930000000{i}", pin="999001")
        a = test_db.execute("INSERT INTO applications (job_id,worker_id,status,channel) VALUES (%s,%s,'completed','sms') RETURNING id",
                            (world.jid, w)).fetchone()[0]
        test_db.execute("INSERT INTO follow_ups (application_id,kind,outcome,due_at) VALUES (%s,'job_end','all_good',now())", (a,))
    assert complaints.compute_trust(db, employer(db, world)) == 100


def test_resolved_or_dismissed_complaints_stop_counting(client, db, test_db, world):
    complaints.record_outcome(db, world.apps[0], "day3", "not_paid", "no pay")
    complaints.record_outcome(db, world.apps[1], "day3", "unsafe", "no helmet")
    assert trust(test_db, world) == 50
    cid = client.get(f"{ADM}/complaints", params={"status": "open"}, headers=world.admin).json()
    by_kind = {c["kind"]: c["id"] for c in cid}
    assert client.post(f"{ADM}/complaints/{by_kind['not_paid']}/dismiss", headers=world.admin).json()["status"] == "dismissed"
    assert trust(test_db, world) == 70
    assert client.post(f"{ADM}/complaints/{by_kind['unsafe']}/resolve", headers=world.admin).json()["status"] == "resolved"
    assert trust(test_db, world) == 80


# ---------------------------------------------------------------- record_outcome
def test_record_outcome_updates_follow_up_and_files_complaint(db, test_db, world):
    test_db.execute("INSERT INTO follow_ups (application_id,kind,due_at) VALUES (%s,'day3',now())", (world.apps[0],))
    complaints.record_outcome(db, world.apps[0], "day3", "paid_less", "paid ₹400 not ₹500")
    fu = test_db.execute("SELECT outcome, note, answered_at FROM follow_ups WHERE application_id=%s", (world.apps[0],)).fetchone()
    assert fu[0] == "paid_less" and fu[1] == "paid ₹400 not ₹500" and fu[2] is not None
    c = test_db.execute("SELECT kind, status, note FROM complaints").fetchall()
    assert c == [("paid_less", "open", "paid ₹400 not ₹500")]
    assert test_db.execute("SELECT action FROM agent_events WHERE agent='followup' ORDER BY id").fetchall()[0][0] == "outcome_recorded"


def test_record_outcome_creates_missing_follow_up_and_dedupes_complaints(db, test_db, world):
    complaints.record_outcome(db, world.apps[0], "day30", "not_paid", None)
    assert test_db.execute("SELECT count(*) FROM follow_ups WHERE kind='day30'").fetchone()[0] == 1
    complaints.record_outcome(db, world.apps[0], "day30", "not_paid", "again")                  # same answer twice
    complaints.record_outcome(db, world.apps[0], "job_end", "not_paid", None)                   # same problem, other follow-up
    assert test_db.execute("SELECT count(*) FROM complaints").fetchone()[0] == 1
    assert trust(test_db, world) == 60                                                          # only one deduction


def test_record_outcome_validation(db, world):
    for args in ((world.apps[0], "day9", "all_good"), (world.apps[0], "day3", "great")):
        with pytest.raises(ApiError) as e:
            complaints.record_outcome(db, *args, None)
        assert e.value.detail["error"]["code"] == "VALIDATION"
    with pytest.raises(ApiError) as e:
        complaints.record_outcome(db, 99999, "day3", "all_good", None)
    assert e.value.detail["error"]["code"] == "APPLICATION_NOT_FOUND"


# ---------------------------------------------------------------- auto-suspend
def test_two_workers_with_money_complaints_suspend_the_employer(client, db, test_db, world):
    other = draft(client, world.h, title="Second job", description="Another job description that is long enough.")
    assert submit(client, world.h, other).json()["status"] == "published"
    complaints.record_outcome(db, world.apps[0], "job_end", "paid_less", "short pay")
    assert status(test_db, world) == "verified"                                      # one worker is not enough
    complaints.record_outcome(db, world.apps[1], "job_end", "not_paid", "no pay")
    assert status(test_db, world) == "suspended"
    statuses = {r[0] for r in test_db.execute("SELECT status FROM jobs WHERE employer_id=%s", (world.emp_id,)).fetchall()}
    assert statuses == {"closed"}
    ev = test_db.execute("SELECT detail FROM agent_events WHERE action='employer_suspended'").fetchone()[0]
    assert ev["jobs_closed"] == 2 and ev["needs_admin_attention"] is True
    assert trust(test_db, world) == 60 - 10 - 20 + 0                                 # 60 base, no verified bonus, -10, -20 -> 30
    r = client.post(f"{EMP}/jobs", json={"title": "x"}, headers=world.h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "EMPLOYER_SUSPENDED"


def test_same_worker_or_non_money_complaints_do_not_suspend(db, test_db, world):
    complaints.record_outcome(db, world.apps[0], "day3", "paid_less", None)
    complaints.record_outcome(db, world.apps[0], "job_end", "not_paid", None)        # same worker twice
    assert status(test_db, world) == "verified"
    complaints.record_outcome(db, world.apps[1], "day3", "unsafe", None)             # unsafe is not a money complaint
    complaints.record_outcome(db, world.apps[2], "day3", "other", None)
    assert status(test_db, world) == "verified"


def test_dismissed_complaints_do_not_count_toward_suspension(client, db, test_db, world):
    complaints.record_outcome(db, world.apps[0], "day3", "not_paid", None)
    cid = client.get(f"{ADM}/complaints", headers=world.admin).json()[0]["id"]
    client.post(f"{ADM}/complaints/{cid}/dismiss", headers=world.admin)
    complaints.record_outcome(db, world.apps[1], "day3", "not_paid", None)
    assert status(test_db, world) == "verified"


def test_unfinished_review_job_is_rejected_on_suspension(client, db, test_db, world):
    jid = draft(client, world.h, title="Borderline", description="Call 9876543210 to join the masons team.")
    assert submit(client, world.h, jid).json()["status"] == "in_review"
    complaints.record_outcome(db, world.apps[0], "day3", "not_paid", None)
    complaints.record_outcome(db, world.apps[1], "day3", "not_paid", None)
    row = test_db.execute("SELECT status, risk_reasons FROM jobs WHERE id=%s", (jid,)).fetchone()
    assert row[0] == "rejected" and "suspended" in row[1][-1]


def test_admin_restore_and_manual_suspend(client, db, test_db, world):
    complaints.record_outcome(db, world.apps[0], "day3", "not_paid", None)
    complaints.record_outcome(db, world.apps[1], "day3", "not_paid", None)
    assert status(test_db, world) == "suspended"
    for ids in [c["id"] for c in client.get(f"{ADM}/complaints", headers=world.admin).json()]:
        client.post(f"{ADM}/complaints/{ids}/dismiss", headers=world.admin)
    r = client.post(f"{ADM}/employers/{world.emp_id}/verify", headers=world.admin)
    assert r.status_code == 200 and r.json()["verification"] == "verified" and r.json()["trust_score"] == 80
    r = client.post(f"{ADM}/employers/{world.emp_id}/suspend", headers=world.admin)
    assert r.json()["verification"] == "suspended" and r.json()["trust_score"] == 60
    assert client.post(f"{ADM}/employers/99999/verify", headers=world.admin).status_code == 404
    assert client.post(f"{ADM}/employers/{world.emp_id}/verify", headers=world.h).status_code == 403


# ---------------------------------------------------------------- employer endpoints
def test_employer_sees_complaints_without_worker_identity_and_can_reply(client, db, test_db, world):
    complaints.record_outcome(db, world.apps[0], "day3", "paid_less", "paid ₹400 not ₹500")
    rows = client.get(f"{EMP}/complaints", headers=world.h).json()
    assert len(rows) == 1 and rows[0]["kind"] == "paid_less" and rows[0]["note"] == "paid ₹400 not ₹500"
    assert rows[0]["job_title"] == "Mason helper" and rows[0]["status"] == "open" and rows[0]["employer_reply"] is None
    assert {"worker_id", "worker_name", "phone", "application_id"} & set(rows[0]) == set()
    r = client.post(f"{EMP}/complaints/{rows[0]['id']}/reply", json={"reply": "We paid the full amount; see receipt."}, headers=world.h)
    assert r.status_code == 200 and r.json()["employer_reply"].startswith("We paid")
    assert client.get(f"{EMP}/complaints", params={"status": "open"}, headers=world.h).json()[0]["employer_reply"]
    assert client.get(f"{EMP}/complaints", params={"status": "resolved"}, headers=world.h).json() == []


def test_employers_cannot_see_or_reply_to_each_others_complaints(client, db, world):
    complaints.record_outcome(db, world.apps[0], "day3", "unsafe", None)
    cid = client.get(f"{EMP}/complaints", headers=world.h).json()[0]["id"]
    other = signup_token(client, "other@test.example", "9876543288")
    assert client.get(f"{EMP}/complaints", headers=other).json() == []
    r = client.post(f"{EMP}/complaints/{cid}/reply", json={"reply": "not mine"}, headers=other)
    assert r.status_code == 404 and r.json()["error"]["code"] == "COMPLAINT_NOT_FOUND"
    assert client.get(f"{EMP}/complaints").status_code == 401


def test_reply_validation_and_closed_complaints(client, db, world):
    complaints.record_outcome(db, world.apps[0], "day3", "unsafe", None)
    cid = client.get(f"{EMP}/complaints", headers=world.h).json()[0]["id"]
    for bad in ("", " ", "x", "y" * 1001, None):
        r = client.post(f"{EMP}/complaints/{cid}/reply", json={"reply": bad}, headers=world.h)
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION", bad
    client.post(f"{ADM}/complaints/{cid}/dismiss", headers=world.admin)
    r = client.post(f"{EMP}/complaints/{cid}/reply", json={"reply": "too late now"}, headers=world.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "COMPLAINT_NOT_OPEN"


def test_admin_complaint_endpoints_are_admin_only_and_show_context(client, db, world):
    complaints.record_outcome(db, world.apps[0], "day3", "not_paid", "no pay")
    assert client.get(f"{ADM}/complaints", headers=world.h).status_code == 403
    assert client.get(f"{ADM}/complaints").status_code == 401
    c = client.get(f"{ADM}/complaints", headers=world.admin).json()[0]
    assert c["employer"]["business_name"] == "Test Works" and c["money_complainants"] == 1 and "worker_name" in c
    assert client.post(f"{ADM}/complaints/{c['id']}/dismiss", headers=world.h).status_code == 403
    assert client.post(f"{ADM}/complaints/99999/dismiss", headers=world.admin).status_code == 404
    client.post(f"{ADM}/complaints/{c['id']}/dismiss", headers=world.admin)
    r = client.post(f"{ADM}/complaints/{c['id']}/resolve", headers=world.admin)
    assert r.status_code == 409 and r.json()["error"]["code"] == "COMPLAINT_NOT_OPEN"


# ---- CMP-03: only a worker who was hired can report on the work ----
@pytest.mark.parametrize("status", ["applied", "screening", "rejected", "withdrawn"])
def test_workers_who_never_worked_cannot_complain(db, test_db, world, status):
    test_db.execute("UPDATE applications SET status=%s WHERE id=%s", (status, world.apps[0]))
    before = trust(test_db, world)
    for call in (lambda: complaints.record_outcome(db, world.apps[0], "day3", "not_paid", None),
                 lambda: complaints.file_complaint(db, world.apps[0], "asked_money")):
        with pytest.raises(ApiError) as e:
            call()
        assert e.value.detail["error"]["code"] == "NOT_HIRED"
    assert test_db.execute("SELECT count(*) FROM complaints").fetchone()[0] == 0
    assert trust(test_db, world) == before


# ---- CMP-02: restoring a suspended employer reopens the jobs the suspension closed ----
def test_restore_reopens_only_the_jobs_the_suspension_closed(client, db, test_db, world):
    closed_by_owner = draft(client, world.h, title="Closed earlier", description="An older job that the owner closed first.")
    submit(client, world.h, closed_by_owner)
    client.post(f"{EMP}/jobs/{closed_by_owner}/close", headers=world.h)
    expired = draft(client, world.h, title="Ends soon", description="A short job that will be over by the restore.")
    submit(client, world.h, expired)
    complaints.record_outcome(db, world.apps[0], "day3", "not_paid", None)
    complaints.record_outcome(db, world.apps[1], "day3", "not_paid", None)
    assert status(test_db, world) == "suspended"
    test_db.execute("UPDATE jobs SET end_date = current_date - 1, start_date = current_date - 3 WHERE id=%s", (expired,))
    r = client.post(f"{ADM}/employers/{world.emp_id}/verify", headers=world.admin)
    assert r.status_code == 200 and r.json()["verification"] == "verified" and r.json()["jobs_reopened"] == 1
    st = dict(test_db.execute("SELECT id, status FROM jobs WHERE employer_id=%s", (world.emp_id,)).fetchall())
    assert st[world.jid] == "published"            # closed by the suspension, reopened
    assert st[closed_by_owner] == "closed"         # the owner's own decision stands
    assert st[expired] == "closed"                 # past its end date: not reopened


def test_verifying_a_pending_employer_reopens_nothing(client, test_db, world):
    test_db.execute("UPDATE employers SET verification='pending' WHERE id=%s", (world.emp_id,))
    r = client.post(f"{ADM}/employers/{world.emp_id}/verify", headers=world.admin)
    assert r.json()["jobs_reopened"] == 0 and r.json()["trust_score"] == 80
