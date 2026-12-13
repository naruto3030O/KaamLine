"""Government schemes: chosen by type of work, sent once each, and a call when the SMS gets no reply."""
import pytest
from sqlalchemy import select

from app.models import Call, Message, Worker
from app.services import ivr, sarvam, schemes
from tests.a_support import db  # noqa: F401

PHONE = "+919811100099"


@pytest.fixture()
def worker(db, monkeypatch):
    monkeypatch.setattr(sarvam, "tts", lambda *a, **k: None)
    w = Worker(phone=PHONE, name="Rahul", pincode="999001", language="hi-IN", categories=["construction"],
               is_adult=True, status="active")
    db.add(w)
    db.flush()
    return w


def test_schemes_for_their_work_come_first(db, worker):
    ids = [s["id"] for s in schemes.for_worker(db, worker)]
    assert ids[:2] == ["pm_vishwakarma", "mgnrega"]                # made for construction workers
    assert ids.index("pmkvy") < ids.index("e_shram")                # youth training before schemes for everyone
    assert "pm_kisan" not in ids and "naps" not in ids              # not for construction


def test_each_scheme_is_sent_once(db, worker):
    first = schemes.send_scheme_sms(db, worker)
    second = schemes.send_scheme_sms(db, worker)
    assert first["id"] == "pm_vishwakarma" and second["id"] == "mgnrega"
    bodies = db.scalars(select(Message.body).where(Message.phone == PHONE, Message.template == "scheme_info")).all()
    assert len(bodies) == 2 and "पीएम विश्वकर्मा" in bodies[0] and "पैसे न दें" in bodies[0]
    while schemes.send_scheme_sms(db, worker):
        pass
    assert schemes.for_worker(db, worker) == []


def test_no_reply_brings_a_call_that_reads_the_scheme(db, worker):
    schemes.send_scheme_sms(db, worker)
    assert schemes.trigger_scheme_calls(db, delay_seconds=0, phone=PHONE) == 1
    assert schemes.trigger_scheme_calls(db, delay_seconds=0, phone=PHONE) == 0      # not twice for one SMS
    call = db.scalar(select(Call).where(Call.phone == PHONE, Call.step == "scheme_call"))
    step = ivr.answer_call(db, call)
    assert "पीएम विश्वकर्मा" in step["prompt_text"] and step["expect"] == "dtmf" and not step["ended"]
    again = ivr.handle_input(db, call, digit="1")
    assert again["prompt_text"] == step["prompt_text"] and not again["ended"]
    bye = ivr.handle_input(db, call, digit="2")
    assert bye["ended"] and call.status == "completed"


def test_a_reply_means_no_call(db, worker):
    schemes.send_scheme_sms(db, worker)
    db.add(Message(phone=PHONE, direction="in", sender=PHONE, body="ok", language="hi-IN"))
    db.flush()
    assert schemes.trigger_scheme_calls(db, delay_seconds=0, phone=PHONE) == 0


def test_not_yet_an_hour_means_no_call(db, worker):
    schemes.send_scheme_sms(db, worker)
    assert schemes.trigger_scheme_calls(db, delay_seconds=3600, phone=PHONE) == 0
