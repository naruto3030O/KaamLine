import datetime as dt

import pytest
from sqlalchemy import text

from app.core.auth import ApiError
from app.services import applications, followup, matching, sms
from tests.a_support import client, db, signup_token  # noqa: F401
from tests.test_a_jobs import JOB
from tests.test_a_matching import add_worker, fake_sms  # noqa: F401
from tests.test_a_submit import draft, submit, verify

EMP = "/api/employer"
FUTURE = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=2)).isoformat()


@pytest.fixture()
def world(client, test_db, db, fake_sms, monkeypatch):
    """One verified employer, one published job (2 openings), three alerted workers. Returns handy ids."""
    h = signup_token(client)
    verify(test_db, "owner@test.example")
    w1 = add_worker(test_db, "+919200000001", pin="999001")
    w2 = add_worker(test_db, "+919200000002", pin="999002")
    w3 = add_worker(test_db, "+919200000003", pin="999002")
    jid = draft(client, h, openings=2)
    assert submit(client, h, jid).json()["alerts_sent"] == 3
    followups = []
    monkeypatch.setattr(followup, "on_hired", lambda db, aid: followups.append(("hired", aid)))
    monkeypatch.setattr(followup, "on_job_ended", lambda db, aid: followups.append(("ended", aid)))
    from tests import test_a_matching
    return type("W", (), dict(h=h, jid=jid, w=[w1, w2, w3], followups=followups, calls=test_a_matching.CALLS))


def count(test_db, sql, *a):
    return test_db.execute(sql, a).fetchone()[0]


def apply(db, world, i=0, channel="sms"):
    return applications.apply(db, world.w[i], world.jid, channel)


def list_apps(client, h, **params):
    r = client.get(f"{EMP}/applications", params=params, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- apply: consent first, then application
def test_apply_writes_consent_then_application_and_marks_alert(db, test_db, world):
    a = apply(db, world, 0, "call")
    assert a.status == "applied" and a.channel == "call"
    consent = test_db.execute("SELECT worker_id, job_id, purpose, channel FROM consent_log").fetchall()
    assert consent == [(world.w[0], world.jid, "share_with_employer", "call")]
    assert count(test_db, "SELECT response FROM job_alerts WHERE worker_id=%s", world.w[0]) == "applied"
    assert [c["template"] for c in world.calls][-1] == "applied"
    assert world.calls[-1]["params"]["business"] == "Test Works" and world.calls[-1]["params"]["job_code"]


def test_consent_and_application_are_one_transaction(db, test_db, world, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("database hiccup after consent and application were added, before commit")
    monkeypatch.setattr(applications, "log_event", boom)
    with pytest.raises(RuntimeError):
        apply(db, world)
    assert count(test_db, "SELECT count(*) FROM consent_log") == 0       # consent and application roll back together
    assert count(test_db, "SELECT count(*) FROM applications") == 0
    assert count(test_db, "SELECT response FROM job_alerts WHERE worker_id=%s", world.w[0]) is None


def test_apply_errors(db, test_db, world):
    apply(db, world, 0)
    with pytest.raises(ApiError) as e:
        apply(db, world, 0)
    assert e.value.detail["error"]["code"] == "ALREADY_APPLIED"
    assert count(test_db, "SELECT count(*) FROM consent_log") == 1       # the failed attempt left nothing behind

    stranger = add_worker(test_db, "+919200000009", pin="999001")
    with pytest.raises(ApiError) as e:
        applications.apply(db, stranger, world.jid, "sms")
    assert e.value.detail["error"]["code"] == "NOT_ALERTED"

    test_db.execute("UPDATE jobs SET status='closed' WHERE id=%s", (world.jid,))
    with pytest.raises(ApiError) as e:
        apply(db, world, 1)
    assert e.value.detail["error"]["code"] == "JOB_CLOSED"
    with pytest.raises(ApiError) as e:
        applications.apply(db, world.w[1], 99999, "sms")
    assert e.value.detail["error"]["code"] == "JOB_CLOSED"
    assert count(test_db, "SELECT count(*) FROM consent_log") == 1


def test_inactive_worker_cannot_apply(db, test_db, world):
    test_db.execute("UPDATE workers SET status='paused' WHERE id=%s", (world.w[0],))
    with pytest.raises(ApiError) as e:
        apply(db, world, 0)
    assert e.value.detail["error"]["code"] == "WORKER_NOT_ACTIVE"


def test_decline_marks_alert_or_withdraws_application(db, test_db, world):
    applications.decline(db, world.w[1], world.jid)
    assert count(test_db, "SELECT response FROM job_alerts WHERE worker_id=%s", world.w[1]) == "declined"
    applications.decline(db, world.w[1], world.jid)                       # twice is fine
    apply(db, world, 0)
    applications.decline(db, world.w[0], world.jid)
    assert count(test_db, "SELECT status FROM applications WHERE worker_id=%s", world.w[0]) == "withdrawn"
    applications.decline(db, world.w[2], 99999)                           # unknown job: no crash


# ---------------------------------------------------------------- employer view: consent and phone hiding
def test_employer_sees_only_workers_who_applied_and_never_the_phone_early(client, db, world):
    assert list_apps(client, world.h) == []                               # 3 workers were alerted, none consented
    apply(db, world, 0)
    rows = list_apps(client, world.h)
    assert len(rows) == 1
    r = rows[0]
    assert r["status"] == "applied" and r["phone"] is None
    assert r["name"] is None or isinstance(r["name"], str)
    assert r["village"] == "Rampur" and r["skills"] == ["construction"] and r["iti_verified"] is False
    assert "km away" in r["why_matched"] and r["distance_km"] == 0.0
    leaked = {"worker_id", "address_text", "safety_word", "language", "pincode", "phone"} & {k for k, v in r.items() if v is not None}
    assert leaked == set()
    assert "+9192" not in str(r)


def test_phone_appears_from_screening_and_hides_again_if_rejected(client, db, world):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    client.post(f"{EMP}/applications/{aid}/screening", json={"screening_at": FUTURE, "place": "Site office, Rampur"}, headers=world.h)
    assert list_apps(client, world.h)[0]["phone"] == "+919200000001"
    client.post(f"{EMP}/applications/{aid}/reject", headers=world.h)
    row = list_apps(client, world.h)[0]
    assert row["status"] == "rejected" and row["phone"] is None


def test_employers_cannot_see_or_touch_each_others_applicants(client, db, test_db, world):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    other = signup_token(client, "other@test.example", "9876543299")
    assert list_apps(client, other) == []
    for call in (lambda: client.post(f"{EMP}/applications/{aid}/screening", json={"screening_at": FUTURE, "place": "Somewhere"}, headers=other),
                 lambda: client.post(f"{EMP}/applications/{aid}/hire", json={"agreed_daily_wage": 500}, headers=other),
                 lambda: client.post(f"{EMP}/applications/{aid}/reject", headers=other),
                 lambda: client.post(f"{EMP}/applications/{aid}/end", headers=other)):
        r = call()
        assert r.status_code == 404 and r.json()["error"]["code"] == "APPLICATION_NOT_FOUND"
    assert list_apps(client, world.h)[0]["status"] == "applied"
    assert client.get(f"{EMP}/applications").status_code == 401


def test_filters_by_job_and_status(client, db, world):
    apply(db, world, 0); apply(db, world, 1)
    aid = list_apps(client, world.h)[0]["id"]
    client.post(f"{EMP}/applications/{aid}/reject", headers=world.h)
    assert len(list_apps(client, world.h, status="applied")) == 1 and len(list_apps(client, world.h, status="rejected")) == 1
    assert len(list_apps(client, world.h, job_id=world.jid)) == 2 and list_apps(client, world.h, job_id=999999) == []
    assert client.get(f"{EMP}/applications", params={"status": "bogus"}, headers=world.h).status_code == 422


# ---------------------------------------------------------------- screening
def invite(client, world, aid, when=FUTURE, place="Site office, Rampur"):
    return client.post(f"{EMP}/applications/{aid}/screening", json={"screening_at": when, "place": place}, headers=world.h)


def test_screening_invite_updates_status_and_sends_sms(client, db, world):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    r = invite(client, world, aid)
    assert r.status_code == 200 and r.json()["status"] == "screening" and r.json()["screening_place"] == "Site office, Rampur"
    sent = world.calls[-1]
    assert sent["template"] == "screening_invite" and sent["params"]["business"] == "Test Works"
    assert sent["params"]["place"] == "Site office, Rampur" and sent["params"]["date_time"]
    assert invite(client, world, aid, place="New place, Bazaar").status_code == 200       # rescheduling is allowed
    assert list_apps(client, world.h)[0]["screening_place"] == "New place, Bazaar"


def test_screening_validation(client, db, world):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    past = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).isoformat()
    for body in ({"screening_at": past, "place": "Office here"}, {"screening_at": "garbage", "place": "Office here"},
                 {"screening_at": FUTURE, "place": " "}, {"place": "Office here"}):
        r = client.post(f"{EMP}/applications/{aid}/screening", json=body, headers=world.h)
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION", body
    assert list_apps(client, world.h)[0]["status"] == "applied"


def test_confirm_screening(client, db, world):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    with pytest.raises(ApiError) as e:
        applications.confirm_screening(db, aid)                           # not invited yet
    assert e.value.detail["error"]["code"] == "INVALID_STATUS"
    invite(client, world, aid)
    assert list_apps(client, world.h)[0]["screening_confirmed"] is False
    applications.confirm_screening(db, aid)
    assert list_apps(client, world.h)[0]["screening_confirmed"] is True
    invite(client, world, aid, place="Changed place")                     # a new invite needs a fresh confirmation
    assert list_apps(client, world.h)[0]["screening_confirmed"] is False
    with pytest.raises(ApiError):
        applications.confirm_screening(db, 99999)


# ---------------------------------------------------------------- hire, reject, end
def to_screening(client, db, world, i):
    apply(db, world, i)
    aid = [a for a in list_apps(client, world.h) if a["status"] == "applied"][0]["id"]
    assert invite(client, world, aid).status_code == 200
    return aid


def hire(client, world, aid, wage):
    return client.post(f"{EMP}/applications/{aid}/hire", json={"agreed_daily_wage": wage}, headers=world.h)


def test_hire_rules(client, db, world):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    r = hire(client, world, aid, 500)
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATUS"        # must be screened first
    invite(client, world, aid)
    r = hire(client, world, aid, 499)
    assert r.status_code == 422 and r.json()["error"]["code"] == "WAGE_BELOW_POSTED"
    for bad in ("500", 0, -5, None, True, 500.5):
        assert client.post(f"{EMP}/applications/{aid}/hire", json={"agreed_daily_wage": bad}, headers=world.h).status_code == 422
    r = hire(client, world, aid, 550)
    assert r.status_code == 200 and r.json()["status"] == "hired" and r.json()["agreed_daily_wage"] == 550 and r.json()["hired_at"]
    assert r.json()["phone"] == "+919200000001"
    receipt = world.calls[-1]
    assert receipt["template"] == "hired_receipt" and receipt["params"]["wage"] == 550
    assert {"business", "wage", "hours", "pay_cycle", "start_date"} <= set(receipt["params"])
    assert world.followups == [("hired", aid)]


def test_openings_filled_blocks_more_hires_and_stops_alerts(client, db, test_db, world):
    ids = [to_screening(client, db, world, i) for i in range(3)]
    assert hire(client, world, ids[0], 500).status_code == 200
    assert hire(client, world, ids[1], 500).status_code == 200            # 2 openings
    r = hire(client, world, ids[2], 500)
    assert r.status_code == 409 and r.json()["error"]["code"] == "OPENINGS_FILLED"
    late = add_worker(test_db, "+919200000008", pin="999001")
    assert matching.alert_job(db, world.jid) == 0                          # filled: no new alerts
    assert count(test_db, "SELECT count(*) FROM job_alerts WHERE worker_id=%s", late) == 0


def test_reject_sends_sms_and_only_from_open_statuses(client, db, world):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    r = client.post(f"{EMP}/applications/{aid}/reject", headers=world.h)
    assert r.json()["status"] == "rejected" and world.calls[-1]["template"] == "rejected"
    assert client.post(f"{EMP}/applications/{aid}/reject", headers=world.h).status_code == 409
    assert invite(client, world, aid).status_code == 409                   # cannot invite a rejected applicant


def test_end_work_completed_or_left_early(client, db, world):
    a1, a2 = to_screening(client, db, world, 0), to_screening(client, db, world, 1)
    assert client.post(f"{EMP}/applications/{a1}/end", headers=world.h).status_code == 409   # not hired yet
    hire(client, world, a1, 500); hire(client, world, a2, 500)
    r = client.post(f"{EMP}/applications/{a1}/end", headers=world.h)
    assert r.json()["status"] == "completed" and r.json()["ended_at"]
    r = client.post(f"{EMP}/applications/{a2}/end", json={"left_early": True}, headers=world.h)
    assert r.json()["status"] == "left_early"
    assert world.followups[-2:] == [("ended", a1), ("ended", a2)]
    assert client.post(f"{EMP}/applications/{a1}/end", headers=world.h).status_code == 409


def test_full_flow_and_job_funnel(client, db, world):
    aid = to_screening(client, db, world, 0)
    applications.confirm_screening(db, aid)
    assert hire(client, world, aid, 520).status_code == 200
    apply(db, world, 1)
    client.post(f"{EMP}/applications/{aid}/end", headers=world.h)
    funnel = client.get(f"{EMP}/jobs/{world.jid}", headers=world.h).json()["funnel"]
    assert funnel == {"alerts": 3, "applied": 2, "screening": 1, "hired": 1}
    assert [a["status"] for a in list_apps(client, world.h, job_id=world.jid)] == ["applied", "completed"]


def test_suspended_employer_cannot_act_on_applicants(client, db, test_db, world):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    test_db.execute("UPDATE employers SET verification='suspended'")
    r = client.post(f"{EMP}/applications/{aid}/reject", headers=world.h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "EMPLOYER_SUSPENDED"


def test_sms_failure_does_not_undo_a_status_change(client, db, world, monkeypatch):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    def down(*a, **k):
        raise RuntimeError("SMS provider down")
    monkeypatch.setattr(sms, "send_sms", down)
    assert invite(client, world, aid).json()["status"] == "screening"


# ---- SEC-01: the screening place goes straight into the worker's SMS ----
def test_screening_place_cannot_carry_contact_details_or_fees(client, db, world):
    apply(db, world, 0)
    aid = list_apps(client, world.h)[0]["id"]
    for place in ("Call 9876543210 first", "Pay Rs 200 fee at the gate", "see bit.ly/abc", "WhatsApp me for the address"):
        r = invite(client, world, aid, place=place)
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION", place
    assert list_apps(client, world.h)[0]["status"] == "applied"
    assert invite(client, world, aid, place="Site office near the Rampur temple").status_code == 200


# ---- JOB-08: employers can close a job; waiting applicants are told, hired workers are not touched ----
def test_close_job_notifies_waiting_applicants_and_stops_the_job(client, db, test_db, world):
    hired = to_screening(client, db, world, 0)
    assert hire(client, world, hired, 500).status_code == 200
    invited = to_screening(client, db, world, 1)
    apply(db, world, 2)
    before = len(world.calls)
    r = client.post(f"{EMP}/jobs/{world.jid}/close", headers=world.h)
    assert r.status_code == 200 and r.json()["status"] == "closed" and r.json()["applicants_notified"] == 2
    statuses = {a["id"]: a["status"] for a in list_apps(client, world.h)}
    assert statuses[hired] == "hired" and statuses[invited] == "rejected"
    assert sorted(a["status"] for a in list_apps(client, world.h)) == ["hired", "rejected", "rejected"]
    assert [c["template"] for c in world.calls[before:]] == ["rejected", "rejected"]
    assert matching.alert_job(db, world.jid) == 0
    r = client.post(f"{EMP}/jobs/{world.jid}/close", headers=world.h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "JOB_NOT_OPEN"


def test_only_the_owner_can_close_and_only_published_jobs(client, world):
    other = signup_token(client, "other@test.example", "9876543299")
    assert client.post(f"{EMP}/jobs/{world.jid}/close", headers=other).status_code == 404
    d = draft(client, world.h)
    assert client.post(f"{EMP}/jobs/{d}/close", headers=world.h).status_code == 409
