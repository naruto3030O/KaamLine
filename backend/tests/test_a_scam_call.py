"""The scam scene is a fake caller Kaam Line cannot interrupt; the worker reports it afterwards on 1800 1800."""
from sqlalchemy import select

from app.core.config import settings
from app.models import FraudReport
from app.services import nlu
from tests.test_a_ivr_youth_noise import client  # noqa: F401  (fixture)
from tests.test_b_menu_apply import _seed_worker_and_job

H = {"X-Sim-Key": settings.SIMULATOR_KEY}


def test_fake_call_offers_no_keys_and_speaks_the_workers_language(client):  # noqa: F811
    c, Session = client
    with Session() as db:
        w, _ = _seed_worker_and_job(db, "+919100000801", "8101")
        w.language = "hi-IN"
        db.commit()
    assert c.post("/api/phone/demo/scam", json={"phone": "+919100000801", "type": "call"}, headers=H).status_code == 200
    cid = c.get("/api/phone/+919100000801/state", headers=H).json()["ringing_call"]["id"]
    step = c.post(f"/api/phone/calls/{cid}/answer", headers=H).json()
    assert step["step"] == "scam_1" and step["expect"] == "none"            # nothing to press: Kaam Line is not on this call
    assert "काम लाइन ऑफिस" in step["prompt_text"] and "दबाएँ" not in step["prompt_text"]


def test_menu_8_reports_a_fake_number(client):  # noqa: F811
    c, Session = client
    with Session() as db:
        _seed_worker_and_job(db, "+919100000802", "8102")
        db.commit()
    cid = c.post("/api/phone/calls", json={"from": "+919100000802", "to": settings.KAAMLINE_NUMBER}, headers=H).json()["call_id"]
    first = c.post(f"/api/phone/calls/{cid}/answer", headers=H).json()
    if first["step"] == "menu_verify_secret":
        c.post(f"/api/phone/calls/{cid}/input", data={"text": "lotus"}, headers=H)
    step = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "8"}, headers=H).json()
    assert step["step"] == "menu_report_scam"
    done = c.post(f"/api/phone/calls/{cid}/input", data={"digit": "9999888777"}, headers=H).json()
    assert "रिपोर्ट दर्ज" in done["prompt_text"] or "report saved" in done["prompt_text"].lower()
    with Session() as db:
        assert db.scalar(select(FraudReport).where(FraudReport.suspect_number == "+919999888777")) is not None


def test_menu_reminds_that_kaam_line_never_asks_for_money():
    from app.services.ivr import _prompt
    assert "कभी पैसे या OTP नहीं मांगती" in _prompt("menu", "hi-IN", value="Asha")
    assert "never asks for money" in _prompt("menu", "en-IN", value="Asha")


def test_translation_budget_fits_the_text_and_is_cached(monkeypatch):
    calls = []
    def fake(prompt, **kw):
        calls.append(kw)
        return "Work line, a government scheme for you."
    monkeypatch.setattr(nlu, "_llm_generate", fake)
    nlu._TRANSLATIONS.clear()
    short = "काम लाइन, आपके लिए सरकारी योजना"
    assert nlu.translate_with_llm(short, "hi-IN", "en-IN") == "Kaam Line, a government scheme for you."   # name kept
    assert calls[-1]["max_tokens"] < 1000 and calls[-1]["timeout"] >= 15             # small budget for a short line
    nlu.translate_with_llm(short, "hi-IN", "en-IN")
    assert len(calls) == 1                                                             # same line again: from the cache
    nlu.translate_with_llm("योजना " * 400, "hi-IN", "en-IN")
    assert calls[-1]["max_tokens"] == 4096                                            # long SMS: full room
