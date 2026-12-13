"""Last day to apply, the trust-score block, real PIN codes and the employer's trust in the job alert."""
import datetime as dt

import pytest

from app.core.auth import ApiError
from app.services import applications, matching
from tests.a_support import client, db, signup_token  # noqa: F401
from tests.test_a_applications import world  # noqa: F401
from tests.test_a_jobs import JOB, TODAY_IST
from tests.test_a_matching import add_worker, fake_sms  # noqa: F401
from tests.test_a_submit import draft, submit, verify

EMP = "/api/employer"
day = lambda n: (TODAY_IST + dt.timedelta(days=n)).isoformat()   # noqa: E731


def post(client, h, **over):
    return client.post(f"{EMP}/jobs", json={**JOB, **over}, headers=h)


# ---------------------------------------------------------------- last day to apply
@pytest.mark.parametrize("over, words", [
    ({"apply_by": None}, "apply_by"),
    ({"apply_by": day(-1)}, "past"),
    ({"apply_by": day(1), "start_date": day(1)}, "before the start date"),
    ({"apply_by": day(3), "start_date": day(2)}, "before the start date"),
])
def test_apply_by_is_required_and_before_the_start(client, over, words):
    r = post(client, signup_token(client), **over)
    assert r.status_code == 422 and words in r.json()["error"]["message"]


def test_apply_by_is_saved_and_shown(client):
    h = signup_token(client)
    j = post(client, h, apply_by=day(0), start_date=day(2)).json()
    assert j["apply_by"] == day(0) and j["applications_open"] is False   # still a draft
    r = client.patch(f"{EMP}/jobs/{j['id']}", json={"apply_by": day(2)}, headers=h)
    assert r.status_code == 422 and "before the start date" in r.json()["error"]["message"]


def expire(test_db, jid):
    """The last day to apply was yesterday (start dates are moved too, to keep the row valid)."""
    test_db.execute("UPDATE jobs SET apply_by = current_date - 1 WHERE id=%s", (jid,))


def test_after_the_last_day_nobody_new_is_alerted_or_can_apply(db, test_db, world):
    applications.apply(db, world.w[0], world.jid, "sms")                  # applied in time
    expire(test_db, world.jid)
    late = add_worker(test_db, "+919200000009", pin="999001")
    assert matching.alert_worker(db, late) == 0                          # new registrations do not get it
    assert matching.jobs_for_worker(db, world.w[1]) == []                # voice menu does not offer it
    with pytest.raises(ApiError) as e:
        applications.apply(db, world.w[1], world.jid, "sms")
    err = e.value.detail["error"]
    assert err["code"] == "JOB_CLOSED" and "closed on" in err["message"]


def test_screening_and_hiring_go_on_after_the_last_day(client, db, test_db, world):
    a = applications.apply(db, world.w[0], world.jid, "sms")
    expire(test_db, world.jid)
    when = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).isoformat()
    r = client.post(f"{EMP}/applications/{a.id}/screening", json={"screening_at": when, "place": "Site office"}, headers=world.h)
    assert r.status_code == 200 and r.json()["status"] == "screening" and r.json()["phone"]   # number shown on invite
    r = client.post(f"{EMP}/applications/{a.id}/hire", json={"agreed_daily_wage": 500}, headers=world.h)
    assert r.status_code == 200 and r.json()["status"] == "hired"
    job = client.get(f"{EMP}/jobs/{world.jid}", headers=world.h).json()
    assert job["applications_open"] is False and job["status"] == "published"


def test_a_draft_whose_last_day_passed_cannot_be_published(client, test_db):
    h = signup_token(client)
    verify(test_db, "owner@test.example")
    jid = draft(client, h)
    expire(test_db, jid)
    r = submit(client, h, jid)
    assert r.status_code == 409 and r.json()["error"]["code"] == "APPLY_BY_PASSED"


# ---------------------------------------------------------------- trust score below 60 blocks posting
def test_new_employers_start_at_60_and_can_post(client):
    h = signup_token(client)
    assert client.get(f"{EMP}/me", headers=h).json()["trust_score"] == 60
    assert post(client, h).status_code == 200


def test_below_60_cannot_create_or_publish(client, test_db):
    h = signup_token(client)
    jid = draft(client, h)
    test_db.execute("UPDATE employers SET trust_score = 50")
    for r in (post(client, h), submit(client, h, jid)):
        assert r.status_code == 403 and r.json()["error"]["code"] == "TRUST_TOO_LOW"
        assert "50" in r.json()["error"]["message"] and "60" in r.json()["error"]["message"]
    test_db.execute("UPDATE employers SET trust_score = 60")          # back on the line: allowed again
    assert post(client, h).status_code == 200


# ---------------------------------------------------------------- trust and the picked place reach the worker
def test_job_alert_carries_trust_and_the_picked_place(client, test_db, fake_sms):
    from tests import test_a_matching
    h = signup_token(client)
    verify(test_db, "owner@test.example")
    test_db.execute("UPDATE employers SET trust_score = 80 WHERE email='owner@test.example'")
    add_worker(test_db, "+919200000001", pin="999001")
    jid = draft(client, h, place="Rampur Bazaar")
    assert submit(client, h, jid).json()["alerts_sent"] == 1
    alert = [c for c in test_a_matching.CALLS if c["template"] == "job_alert"][-1]
    assert alert["params"]["trust"] == 80 and alert["params"]["village"] == "Rampur Bazaar"
    job = client.get(f"{EMP}/jobs/{jid}", headers=h).json()
    assert job["place"] == "Rampur Bazaar" and "Trusted employer." in job["sms_preview"] and alert["params"]["trust_note"] == " · भरोसेमंद मालिक"


def test_any_real_pin_code_can_be_used(client, test_db):
    """The test database only has the demo PINs; a real one is added on first use from the data file."""
    h = signup_token(client)
    j = post(client, h, pincode="110030", place="Mehrauli").json()
    assert j["pincode"] == "110030" and j["place"] == "Mehrauli" and j["state"] == "Delhi"
    assert abs(j["lat"] - 28.52) < 0.05 and abs(j["lng"] - 77.18) < 0.05
    assert post(client, h, pincode="000000").status_code == 422
    test_db.execute("DELETE FROM jobs WHERE pincode = '110030'")          # leave the shared test database as found
    test_db.execute("DELETE FROM pincodes WHERE pincode = '110030'")
