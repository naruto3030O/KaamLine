"""Jobs on the same days: one 'pick one' SMS instead of separate alerts; no alerts while hired on those days."""
import datetime as dt

from app.services import matching
from tests.a_support import client, db, signup_token  # noqa: F401
from tests.test_a_jobs import TODAY_IST
from tests.test_a_matching import CALLS, add_worker, fake_sms  # noqa: F401
from tests.test_a_submit import draft, submit, verify

day = lambda n: (TODAY_IST + dt.timedelta(days=n)).isoformat()   # noqa: E731


def employer(client, test_db, email="owner@test.example", phone="9876543210"):
    h = signup_token(client, email, phone)
    verify(test_db, email)
    return h


def publish(client, h, **over):
    jid = draft(client, h, **over)
    r = submit(client, h, jid)
    assert r.status_code == 200 and r.json()["status"] == "published", r.text
    return jid


def test_a_second_job_on_the_same_days_comes_as_one_choice_sms(client, test_db, fake_sms):
    w = add_worker(test_db, "+919200000001", pin="999001", lang="en-IN")
    a = employer(client, test_db)
    publish(client, a, title="Mason helper", start_date=day(3), end_date=day(8), apply_by=day(1))
    b = employer(client, test_db, "two@test.example", "9876543211")
    publish(client, b, title="Site labourer", daily_wage=550, start_date=day(5), end_date=day(10), apply_by=day(2))
    assert [c["template"] for c in CALLS] == ["job_alert", "job_choice"]
    choice = CALLS[-1]["params"]
    assert choice["count"] == 2
    first, second = choice["lines"].split("\n")
    assert first.startswith("1) Site labourer, Rampur 0 km, Rs 550/day, 6 days, code ")   # the new job first
    assert second.startswith("2) Mason helper, Rampur 0 km, Rs 500/day, 6 days, code ")
    assert test_db.execute("SELECT count(*) FROM job_alerts WHERE worker_id=%s", (w,)).fetchone()[0] == 2


def test_jobs_on_different_days_stay_separate_alerts(client, test_db, fake_sms):
    add_worker(test_db, "+919200000001", pin="999001")
    a = employer(client, test_db)
    publish(client, a, start_date=day(3), end_date=day(4), apply_by=day(1))
    publish(client, a, title="Later job", start_date=day(10), end_date=day(12), apply_by=day(8))
    assert [c["template"] for c in CALLS] == ["job_alert", "job_alert"]


def test_answered_jobs_are_not_listed_again(client, test_db, fake_sms, db):
    from app.services import applications
    w = add_worker(test_db, "+919200000001", pin="999001")
    a = employer(client, test_db)
    first = publish(client, a, start_date=day(3), end_date=day(8), apply_by=day(1))
    applications.apply(db, w, first, "sms")                          # already applied to the first job
    publish(client, a, title="Second", start_date=day(4), end_date=day(6), apply_by=day(2))
    assert CALLS[-1]["template"] == "job_alert"


def test_hindi_choice_lines(client, test_db, fake_sms):
    add_worker(test_db, "+919200000001", pin="999001", lang="hi-IN")
    a = employer(client, test_db)
    publish(client, a, start_date=day(3), end_date=day(8), apply_by=day(1))
    publish(client, a, title="Shop helper", pay_unit="month", monthly_salary=12000, daily_wage=None,
            job_length="long_term", start_date=day(5), apply_by=day(2), category="construction")
    lines = CALLS[-1]["params"]["lines"]
    assert "₹12000/महीना" in lines and "लंबे समय का" in lines and "₹500/दिन" in lines and "कोड " in lines


def test_a_worker_hired_on_those_days_is_not_alerted(client, test_db, fake_sms):
    w = add_worker(test_db, "+919200000001", pin="999001")
    a = employer(client, test_db)
    first = publish(client, a, start_date=day(3), end_date=day(8), apply_by=day(1))
    test_db.execute("INSERT INTO applications (job_id,worker_id,status,channel) VALUES (%s,%s,'hired','sms')", (first, w))
    CALLS.clear()
    publish(client, a, title="Clashing", start_date=day(5), end_date=day(9), apply_by=day(2))
    assert CALLS == []
    later = publish(client, a, title="After the first ends", start_date=day(10), end_date=day(12), apply_by=day(8))
    assert [c["template"] for c in CALLS] == ["job_alert"] and CALLS[0]["job_id"] == later


def test_registration_sends_one_choice_for_jobs_on_the_same_days(client, test_db, fake_sms, db):
    a = employer(client, test_db)
    publish(client, a, title="Job A", start_date=day(3), end_date=day(8), apply_by=day(1))
    publish(client, a, title="Job B", start_date=day(4), end_date=day(9), apply_by=day(2))
    publish(client, a, title="Job C", start_date=day(20), end_date=day(22), apply_by=day(15))
    CALLS.clear()
    w = add_worker(test_db, "+919200000009", pin="999001")
    assert matching.alert_worker(db, w) == 3
    assert sorted(c["template"] for c in CALLS) == ["job_alert", "job_choice"]   # A+B together, C alone
    assert test_db.execute("SELECT count(*) FROM job_alerts WHERE worker_id=%s", (w,)).fetchone()[0] == 3


def test_open_ended_jobs_count_as_running_for_a_while():
    from types import SimpleNamespace as J
    start = dt.date(2026, 1, 1)
    short = J(start_date=start, end_date=None, job_length="short")
    long_term = J(start_date=start, end_date=None, job_length="long_term")
    later = J(start_date=start + dt.timedelta(days=30), end_date=None, job_length="short")
    assert not matching.jobs_clash(short, later) and matching.jobs_clash(long_term, later)


def test_workers_see_trust_in_words_not_numbers():
    assert matching.trust_words(90, "hi-IN") == "बहुत भरोसेमंद मालिक" and matching.trust_words(80, "en-IN") == "Trusted employer"
    assert matching.trust_words(60, "hi-IN") == "मालिक की जाँच जारी" and matching.trust_words(65, "ta-IN") == "मालिक की जाँच जारी"
