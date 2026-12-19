"""No reply to a job SMS: the reminder call reads the job and takes 1 (want it) or 2 (thanks, goodbye)."""
from sqlalchemy import select

from app.core.config import settings
from app.models import Application, Message
from app.services import sms
from tests.test_a_ivr_youth_noise import client  # noqa: F401  (fixture)
from tests.test_b_menu_apply import _seed_worker_and_job

H = {"X-Sim-Key": settings.SIMULATOR_KEY}


def _alert(Session, phone, code, lang="hi-IN"):
    with Session() as db:
        w, job = _seed_worker_and_job(db, phone, code)
        w.language = lang
        sms.send_sms(db, phone, "job_alert", lang, {"job_code": code, "title": "Helper", "wage": 500, "hours": "8",
                                                    "days": 6, "village": "Rampur", "km": "1", "trust_note": "",
                                                    "pay": "500 रुपये रोज़"}, job_id=job.id)
        db.commit()
        return job.id


def _answer_reminder(c, phone):
    assert c.post("/api/phone/demo/run-reminders", json={"phone": phone, "delay_seconds": 0}, headers=H).json()["triggered"] == 1
    cid = c.get(f"/api/phone/{phone}/state", headers=H).json()["ringing_call"]["id"]
    return cid, c.post(f"/api/phone/calls/{cid}/answer", headers=H).json()


def test_job_sms_asks_for_code_01_or_02(client):  # noqa: F811
    c, Session = client
    _alert(Session, "+919100000701", "7101")
    body = c.get("/api/phone/+919100000701/messages", headers=H).json()[0]["body"]
    assert "7101-01" in body and "7101-02" in body and "4 दबाएँ" not in body


def test_reminder_reads_the_job_and_2_ends_with_thanks(client):  # noqa: F811
    c, Session = client
    jid = _alert(Session, "+919100000702", "7102")
    cid, ans = _answer_reminder(c, "+919100000702")
    assert ans["step"] == "job_reminder"
    assert "काम कोड 7102 से एक काम मिला है" in ans["prompt_text"] and "500 रुपये रोज़" in ans["prompt_text"]
    assert "1 दबाएँ" in ans["prompt_text"] and "2 दबाएँ" in ans["prompt_text"]
    again = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "7"}, headers=H).json()
    assert again["step"] == "job_reminder" and not again["ended"]  # a wrong key repeats the job
    done = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "2"}, headers=H).json()
    assert done["ended"] is True and "विकल्प चुनने के लिए धन्यवाद" in done["prompt_text"]
    with Session() as db:
        assert db.scalar(select(Application).where(Application.job_id == jid, Application.status == "applied")) is None


def test_reply_code_01_counts_as_a_reply_so_no_reminder(client):  # noqa: F811
    c, Session = client
    _alert(Session, "+919100000703", "7103")
    c.post("/api/phone/+919100000703/messages", json={"body": "7103-01"}, headers=H)
    r = c.post("/api/phone/demo/run-reminders", json={"phone": "+919100000703", "delay_seconds": 0}, headers=H).json()
    assert r["triggered"] == 0
    with Session() as db:
        assert db.scalar(select(Message).where(Message.phone == "+919100000703", Message.direction == "in")) is not None


def test_an_unrelated_reply_does_not_cancel_the_reminder(client):  # noqa: F811
    """A reply to something else (a scam SMS, a scheme SMS) must not count as answering the job."""
    c, Session = client
    _alert(Session, "+919100000704", "7104")
    c.post("/api/phone/+919100000704/messages", json={"body": "0"}, headers=H)          # e.g. reporting a scam SMS
    r = c.post("/api/phone/demo/run-reminders", json={"phone": "+919100000704", "delay_seconds": 0}, headers=H).json()
    assert r["triggered"] == 1


def test_declining_the_job_by_sms_stops_the_reminder(client):  # noqa: F811
    c, Session = client
    _alert(Session, "+919100000705", "7105")
    c.post("/api/phone/+919100000705/messages", json={"body": "7105-02"}, headers=H)
    r = c.post("/api/phone/demo/run-reminders", json={"phone": "+919100000705", "delay_seconds": 0}, headers=H).json()
    assert r["triggered"] == 0
