"""Young first-timers get three easy jobs; unclear voice or echo is ignored instead of moving the call on."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.services.ivr import _is_noise, _prompt, _youth_signal
from tests.conftest import TEST_DB

H = {"X-Sim-Key": settings.SIMULATOR_KEY}


@pytest.fixture()
def client(test_db):
    engine = create_engine(make_url(settings.DATABASE_URL).set(database=TEST_DB), pool_pre_ping=True)
    Session = sessionmaker(bind=engine, expire_on_commit=False)

    def _override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c, Session
    app.dependency_overrides.clear()
    engine.dispose()


def _to_work_step(c, phone):
    call_id = c.post("/api/phone/calls", json={"from": phone, "to": settings.KAAMLINE_NUMBER}, headers=H).json()["call_id"]
    c.post(f"/api/phone/calls/{call_id}/answer", headers=H)
    for data in ({"digit": "1"}, {"digit": "1"}, {"digit": "1"}, {"text": "Ravi"}, {"digit": "1"},
                 {"text": "Rampur"}, {"digit": "1"}, {"digit": "999001"}):
        c.post(f"/api/phone/calls/{call_id}/input", data=data, headers=H)
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=H).json()
    assert step["step"] == "work"
    return call_id


def test_youth_signal_reads_schooling_and_no_skill():
    assert _youth_signal("मुझे कोई काम नहीं आता, मैं 10वीं पास हूँ") == (True, "10th")
    assert _youth_signal("main 12th pass hu")[1] == "12th"
    assert _youth_signal("दसवीं पास")[1] == "10th"
    assert _youth_signal("10 km tak ja sakta hu") == (False, None)
    assert _youth_signal("दुकान का काम") == (False, None)


def test_echo_and_silence_are_noise_but_real_answers_are_not():
    assert _is_noise("", "work", "hi-IN")
    assert _is_noise(_prompt("work", "hi-IN"), "work", "hi-IN")
    assert not _is_noise("दुकान", "work", "hi-IN")
    assert not _is_noise("मुझे फैक्ट्री या दुकान का काम चाहिए", "work", "hi-IN")


def test_no_skill_10th_pass_gets_three_easy_jobs(client):
    c, _ = client
    phone = "+919876543301"
    call_id = _to_work_step(c, phone)
    step = c.post(f"/api/phone/calls/{call_id}/input",
                  data={"text": "मुझे कोई काम नहीं आता, मैं 10वीं पास हूँ"}, headers=H).json()
    assert step["step"] == "work_youth" and step["expect"] == "dtmf"
    assert "कोई बात नहीं" in step["prompt_text"]
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "5"}, headers=H).json()
    assert step["step"] == "work_youth"  # a wrong key repeats the three choices
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=H).json()
    assert step["step"] == "work_role_confirm" and step["prompt_text"].startswith("आपने दुकान, कैशियर या कंप्यूटर चुना है")
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "2"}, headers=H).json()
    assert step["step"] == "work_youth"  # 2 goes back to the three choices
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=H)
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "1"}, headers=H).json()
    assert step["step"] == "work_more"
    msgs = c.get(f"/api/phone/{phone}/messages", headers=H).json()
    assert any("सिखाया" in m["body"] for m in msgs)


def test_unclear_voice_is_ignored_twice_and_never_jumps_to_the_groups(client):
    c, _ = client
    call_id = _to_work_step(c, "+919876543302")
    for _ in range(2):
        step = c.post(f"/api/phone/calls/{call_id}/input", data={"text": ""}, headers=H).json()
        assert step["ignored"] is True and step["step"] == "work" and step["prompt_text"] == ""
    # then a real answer goes through as normal
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"text": "दुकान का काम"}, headers=H).json()
    assert step["step"] != "work_groups" and not step.get("ignored")


def test_star_repeats_and_silence_repeats_warns_then_ends(client):
    c, _ = client
    call_id = _to_work_step(c, "+919876543303")
    first = c.post(f"/api/phone/calls/{call_id}/input", data={"text": "मुझे कोई काम नहीं आता"}, headers=H).json()
    assert first["step"] == "work_youth"
    again = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "*"}, headers=H).json()
    assert again["step"] == "work_youth" and again["prompt_text"] == first["prompt_text"]
    s1 = c.post(f"/api/phone/calls/{call_id}/input", data={"silence": "true"}, headers=H).json()
    assert s1["step"] == "work_youth" and s1["prompt_text"].startswith("आपने कोई जवाब नहीं दिया")
    assert first["prompt_text"] in s1["prompt_text"]
    s2 = c.post(f"/api/phone/calls/{call_id}/input", data={"silence": "true"}, headers=H).json()
    assert "वरना यह कॉल अपने आप समाप्त" in s2["prompt_text"] and not s2["ended"]
    s3 = c.post(f"/api/phone/calls/{call_id}/input", data={"silence": "true"}, headers=H).json()
    assert s3["ended"] is True


def test_role_list_names_first_then_key(client):
    c, _ = client
    call_id = _to_work_step(c, "+919876543304")
    c.post(f"/api/phone/calls/{call_id}/input", data={"text": "fresher"}, headers=H)
    c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "9"}, headers=H)
    step = c.post(f"/api/phone/calls/{call_id}/input", data={"digit": "8"}, headers=H).json()
    assert step["step"] == "work_group_roles"
    assert step["prompt_text"].startswith("होटल हेल्पर के लिए 1 दबाएँ। वेटर के लिए 2 दबाएँ")
