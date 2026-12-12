"""Monthly salaries, how long a job lasts, how the worker is paid, and hiring on a monthly salary."""
import datetime as dt

import pytest

from app.services import applications
from app.services.listing_check import REASON, evaluate
from app.services.pay import per_day
from tests.a_support import client, db, signup_token  # noqa: F401
from tests.test_a_jobs import JOB
from tests.test_a_matching import add_worker, fake_sms  # noqa: F401
from tests.test_a_submit import draft, submit, verify

EMP = "/api/employer"
MONTHLY = {**JOB, "pay_unit": "month", "monthly_salary": 12000, "daily_wage": None, "pay_cycle": "weekly",
           "job_length": "long_term", "payment_method": "upi", "training_given": True, "pf_esi": True,
           "end_date": None}


def test_per_day_value_of_a_monthly_salary():
    assert per_day(12000, 6) == 462          # 26 working days in an average month
    assert per_day(12000, 5) == 554


def test_monthly_long_term_job_is_saved_and_explained(client):
    h = signup_token(client)
    r = client.post(f"{EMP}/jobs", json=MONTHLY, headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert (j["pay_unit"], j["monthly_salary"], j["daily_wage"], j["pay_cycle"]) == ("month", 12000, 462, "monthly")
    assert (j["job_length"], j["payment_method"], j["training_given"], j["pf_esi"]) == ("long_term", "upi", True, True)
    assert "Rs 12000/month" in j["sms_preview"] and "Long-term job, training given." in j["sms_preview"]


def test_daily_job_still_works_and_defaults_are_safe(client):
    j = client.post(f"{EMP}/jobs", json=JOB, headers=signup_token(client)).json()
    assert (j["pay_unit"], j["monthly_salary"], j["job_length"], j["payment_method"]) == ("day", None, "short", None)
    assert "Rs 500/day" in j["sms_preview"] and "Long-term" not in j["sms_preview"]


@pytest.mark.parametrize("over, words", [
    ({"monthly_salary": None}, "monthly salary"),
    ({"monthly_salary": 500}, "Monthly salary"),
    ({"pay_unit": "week"}, "per day or per month"),
    ({"job_length": "forever"}, "how long"),
    ({"payment_method": "cheque"}, "cash, UPI or bank"),
])
def test_bad_pay_or_length_is_refused(client, over, words):
    r = client.post(f"{EMP}/jobs", json={**MONTHLY, **over}, headers=signup_token(client))
    assert r.status_code == 422 and words in r.json()["error"]["message"]


def test_daily_job_needs_a_daily_wage(client):
    r = client.post(f"{EMP}/jobs", json={**JOB, "daily_wage": None}, headers=signup_token(client))
    assert r.status_code == 422 and "daily_wage" in r.json()["error"]["message"]


def test_a_long_term_job_has_no_end_date(client):
    end = (dt.date.today() + dt.timedelta(days=30)).isoformat()
    j = client.post(f"{EMP}/jobs", json={**JOB, "job_length": "long_term", "end_date": end},
                    headers=signup_token(client)).json()
    assert j["end_date"] is None


def test_low_salary_is_judged_per_day_too():
    r = evaluate(title="Site helper", description="Help at a building site near the school.", category="construction",
                 daily_wage=per_day(5000, 6), employer_verified=True, duplicate_text=False, hours_per_day=8)
    assert r.decision == "review" and REASON["low_wage"] in r.reasons      # 5000/month = 192/day


# ---------------------------------------------------------------- hiring on a monthly salary
@pytest.fixture()
def monthly_screening(client, test_db, db, fake_sms):
    h = signup_token(client)
    verify(test_db, "owner@test.example")
    w = add_worker(test_db, "+919200000001", pin="999001")
    jid = draft(client, h, **{k: v for k, v in MONTHLY.items() if k not in JOB or k in ("daily_wage", "end_date")})
    assert submit(client, h, jid).json()["alerts_sent"] == 1
    a = applications.apply(db, w, jid, "sms")
    when = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).isoformat()
    assert client.post(f"{EMP}/applications/{a.id}/screening", json={"screening_at": when, "place": "Site office"},
                       headers=h).status_code == 200
    return h, a.id


def test_monthly_job_is_hired_on_a_monthly_salary(client, monthly_screening):
    from tests import test_a_matching
    h, aid = monthly_screening
    r = client.post(f"{EMP}/applications/{aid}/hire", json={"agreed_monthly_salary": 11000}, headers=h)
    assert r.status_code == 422 and r.json()["error"]["code"] == "WAGE_BELOW_POSTED" and "12000" in r.json()["error"]["message"]
    r = client.post(f"{EMP}/applications/{aid}/hire", json={"agreed_daily_wage": 500}, headers=h)
    assert r.status_code == 422 and "monthly salary" in r.json()["error"]["message"]
    r = client.post(f"{EMP}/applications/{aid}/hire", json={"agreed_monthly_salary": 13000}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["agreed_monthly_salary"] == 13000 and r.json()["agreed_daily_wage"] == per_day(13000, 6)
    receipt = [c for c in test_a_matching.CALLS if c["template"] == "hired_receipt"][-1]["params"]
    assert receipt["pay"] == "Rs 13000/month" and receipt["payment_method"] == "upi" and receipt["pay_cycle"] == "monthly"
    alert = [c for c in test_a_matching.CALLS if c["template"] == "job_alert"][-1]["params"]
    assert (alert["pay_unit"], alert["monthly_salary"], alert["job_length"]) == ("month", 12000, "long_term")
    assert alert["pay"] == "Rs 12000/month"
