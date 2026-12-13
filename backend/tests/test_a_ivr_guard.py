"""Classic IVR: questions in the middle of a step, off-topic warnings, and blocking repeat callers."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from app.models import AgentEvent, Call
from app.services import ivr, ivr_guard, nlu, sarvam
from tests.a_support import db  # noqa: F401

PHONE = "+919811122233"


@pytest.fixture()
def quiet(monkeypatch):
    """No network: speech is not synthesised and the AI answers from a script."""
    monkeypatch.setattr(sarvam, "tts", lambda text, lang, *a, **k: None)
    answers: list[dict] = []

    def fake_llm(prompt, *, json_mode=False, timeout=4.5):
        return json.dumps(answers.pop(0)) if answers else json.dumps({"kind": "step", "reply": ""})
    monkeypatch.setattr(nlu, "_llm_generate", fake_llm)
    return answers


def register_call(db, step="name"):
    call = Call(phone=PHONE, direction="out", purpose="register", status="active", step=step, context={"lang": "hi-IN"})
    db.add(call)
    db.flush()
    return call


def say(db, call, text):
    return ivr.handle_input(db, call, text=text)


def test_a_kaam_line_question_is_answered_and_the_step_repeats(db, quiet):
    call = register_call(db)
    quiet.append({"kind": "kaam_line_question", "reply": "काम लाइन पूरी तरह मुफ़्त है।"})
    res = say(db, call, "kya isme paise lagte hain?")
    assert res["prompt_text"].startswith("काम लाइन पूरी तरह मुफ़्त है।") and call.step == "name" and not res["ended"]
    assert (call.context or {}).get("off_topic", 0) == 0


def test_off_topic_three_times_redirects_warns_then_ends(db, quiet):
    call = register_call(db)
    quiet.extend([{"kind": "off_topic", "reply": ""}] * 3)
    first = say(db, call, "aaj cricket match kaun jeeta?")
    assert first["prompt_text"].startswith(ivr_guard.text("redirect", "hi-IN")) and not first["ended"] and call.step == "name"
    second = say(db, call, "koi film batao kaun si dekhu?")
    assert second["prompt_text"].startswith(ivr_guard.text("warn", "hi-IN")) and not second["ended"]
    third = say(db, call, "mausam kaisa hai?")
    assert third["ended"] and third["prompt_text"] == ivr_guard.text("end", "hi-IN") and call.status == "completed"
    ev = db.query(AgentEvent).filter_by(action=ivr_guard.ACTION).all()
    assert len(ev) == 1 and ev[0].detail["phone"] == PHONE


def test_a_normal_answer_goes_through_the_usual_flow(db, quiet):
    call = register_call(db)
    res = say(db, call, "Ramesh Kumar")                 # no question words: no AI call, normal step
    assert call.step == "name_confirm" and not res["ended"]


def test_without_ai_a_simple_word_check_decides(db, monkeypatch):
    monkeypatch.setattr(sarvam, "tts", lambda *a, **k: None)
    monkeypatch.setattr(nlu, "_llm_generate", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("offline")))
    monkeypatch.setattr(nlu, "answer_worker_question", lambda q, lang, step: None)
    assert ivr_guard.judge("kaam kab milega?", "hi-IN", "name") == ("answer", None)
    assert ivr_guard.judge("cricket ka score kya hai?", "hi-IN", "name") == ("off_topic", None)


def misuse(db, days_ago: float):
    db.add(AgentEvent(agent="fraud_shield", action=ivr_guard.ACTION, detail={"phone": PHONE},
                      created_at=datetime.now(timezone.utc) - timedelta(days=days_ago)))
    db.flush()


def test_block_grows_7_days_then_30_days_then_always(db):
    assert ivr_guard.blocked(db, PHONE) is None
    misuse(db, 20)
    assert ivr_guard.blocked(db, PHONE) is None                       # 1st time: the call just ended
    misuse(db, 1)
    assert ivr_guard.blocked(db, PHONE) == "blocked_for_now"          # 2nd: 7 days
    assert ivr_guard.blocked(db, PHONE, now=datetime.now(timezone.utc) + timedelta(days=7)) is None
    misuse(db, 0)
    assert ivr_guard.blocked(db, PHONE, now=datetime.now(timezone.utc) + timedelta(days=20)) == "blocked_for_now"  # 3rd: 30 days
    assert ivr_guard.blocked(db, PHONE, now=datetime.now(timezone.utc) + timedelta(days=31)) is None
    misuse(db, 0)
    assert ivr_guard.blocked(db, PHONE, now=datetime.now(timezone.utc) + timedelta(days=3650)) == "blocked_always"


def test_a_blocked_caller_hears_one_message_and_the_call_ends(db, quiet, monkeypatch):
    monkeypatch.setattr(ivr.settings, "KAAMLINE_NUMBER", "18001800")
    misuse(db, 2)
    misuse(db, 1)
    call, behaviour = ivr.start_call(db, PHONE, "18001800")
    assert behaviour == "connect" and call.step == "blocked"
    res = ivr.answer_call(db, call)
    assert res["ended"] and res["prompt_text"] == ivr_guard.text("blocked_for_now", "hi-IN") and call.status == "completed"


def test_other_numbers_are_not_affected(db, monkeypatch):
    monkeypatch.setattr(ivr.settings, "KAAMLINE_NUMBER", "18001800")
    for _ in range(4):
        misuse(db, 0)
    assert ivr_guard.blocked(db, "+919800000000") is None
