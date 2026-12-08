"""Sarvam second opinion: adapter behaviour with a fake HTTP server (no network, no real key)."""
import json
import logging

import httpx
import pytest

from app.core.config import settings
from app.services import listing_check, listing_llm
from tests.a_support import client, signup_token  # noqa: F401
from tests.test_a_submit import draft, submit

FAKE_KEY = "sk-test-0000-not-a-real-key"
BENGALI_FEE = "কাজে যোগ দিতে ৫০০ টাকা রেজিস্ট্রেশন ফি জমা দিন।"       # "Deposit a Rs 500 registration fee to join"


def fake_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def reply(content, status=200):
    return lambda request: httpx.Response(status, json={"choices": [{"message": {"role": "assistant", "content": content}}]})


@pytest.fixture()
def key(monkeypatch):
    monkeypatch.setattr(settings, "SARVAM_API_KEY", FAKE_KEY)


def test_no_key_means_rules_only_and_no_request(monkeypatch):
    monkeypatch.setattr(settings, "SARVAM_API_KEY", "")
    assert listing_llm.llm_provider() is None
    called = []
    assert listing_llm.sarvam_second_opinion("x", client=fake_client(lambda r: called.append(r))) is None and called == []


def test_request_shape_and_key_header(key):
    seen = {}
    def handler(request):
        seen["url"], seen["key"], seen["body"] = str(request.url), request.headers.get("api-subscription-key"), json.loads(request.content)
        return reply('{"risk": 90, "reasons": ["Asks for a fee"]}')(request)
    out = listing_llm.sarvam_second_opinion("PROMPT", client=fake_client(handler))
    assert json.loads(out) == {"risk": 90, "reasons": ["Asks for a fee"]}
    assert seen["url"] == "https://api.sarvam.ai/v1/chat/completions" and seen["key"] == FAKE_KEY
    assert seen["body"]["model"] == settings.SARVAM_LLM_MODEL and seen["body"]["temperature"] == 0
    assert seen["body"]["messages"][-1] == {"role": "user", "content": "PROMPT"}
    assert listing_llm.llm_provider() is listing_llm.sarvam_second_opinion


def test_json_is_pulled_out_of_fences_and_think_blocks(key):
    wrapped = '<think>the user wants {"risk": 0}</think>\n```json\n{"risk": 75, "reasons": ["fee"]}\n```'
    assert json.loads(listing_llm.sarvam_second_opinion("p", client=fake_client(reply(wrapped))))["risk"] == 75


@pytest.mark.parametrize("handler", [
    reply('{"risk": 90}', status=401), reply('{"risk": 90}', status=500), reply("I think it is risky"), reply(None),
    lambda r: httpx.Response(200, text="<html>gateway error</html>"),
    lambda r: (_ for _ in ()).throw(httpx.ReadTimeout("slow")),
])
def test_any_failure_returns_none_so_rules_decide(key, handler):
    assert listing_llm.sarvam_second_opinion("p", client=fake_client(handler)) is None


def test_the_key_is_never_logged(key, caplog):
    caplog.set_level(logging.DEBUG)
    listing_llm.sarvam_second_opinion("p", client=fake_client(reply("x", status=403)))
    listing_llm.sarvam_second_opinion("p", client=fake_client(lambda r: (_ for _ in ()).throw(httpx.ConnectError("down"))))
    assert FAKE_KEY not in caplog.text and "403" in caplog.text


def test_submit_uses_the_second_opinion_and_logs_it(client, test_db, monkeypatch):
    """Bengali fee text passes the English/Hindi rules; the second opinion is what blocks it."""
    h = signup_token(client)
    test_db.execute("UPDATE employers SET verification='verified'")
    seen = []
    def fake_llm(prompt):
        seen.append(prompt)
        return '{"risk": 92, "flags": ["asks_money"], "reasons": ["Asks workers to pay a registration fee"]}'
    monkeypatch.setattr(listing_check, "llm_provider", lambda: fake_llm)
    jid = draft(client, h, description=BENGALI_FEE)
    d = submit(client, h, jid).json()
    assert d["status"] == "rejected" and d["risk_score"] == 70
    assert d["risk_reasons"] == ["Asks workers to pay money (a fee, deposit or registration charge). Kaam Line workers never pay."]
    assert BENGALI_FEE in seen[0] and "<job_listing>" in seen[0]
    ev = test_db.execute("SELECT detail FROM agent_events WHERE job_id=%s AND agent='listing_check'", (jid,)).fetchone()[0]
    assert ev["llm_used"] is True and ev["llm_risk"] == 92 and ev["llm_reasons"] == ["Asks workers to pay a registration fee"]
    assert {"rule": "llm:asks_money", "points": 70} in ev["signals"]


def test_submit_without_a_working_llm_still_decides_by_rules(client, test_db, monkeypatch):
    h = signup_token(client)
    monkeypatch.setattr(listing_check, "llm_provider", lambda: (lambda prompt: None))     # Sarvam down
    d = submit(client, h, draft(client, h, description="Pay ₹500 registration fee to join")).json()
    assert d["status"] == "rejected" and d["risk_score"] >= 70


def test_running_out_of_tokens_is_logged_and_falls_back(key, caplog):
    """sarvam-105b can spend its whole budget reasoning and return empty content (seen live with max_tokens=1500)."""
    out_of_room = lambda r: httpx.Response(200, json={"choices": [{"finish_reason": "length", "message": {"content": "\n"}}]})
    assert listing_llm.sarvam_second_opinion("p", client=fake_client(out_of_room)) is None
    assert "ran out of tokens" in caplog.text


def test_enough_room_to_reason_and_answer(key):
    seen = {}
    def handler(request):
        seen["max_tokens"] = json.loads(request.content)["max_tokens"]
        return reply('{"risk": 0, "reasons": []}')(request)
    listing_llm.sarvam_second_opinion("p", client=fake_client(handler))
    assert seen["max_tokens"] >= 4096


def test_submit_ignores_a_vague_llm_worry(client, test_db, monkeypatch):
    """The live case: an honest job, Sarvam worried about a missing wage. It must publish."""
    h = signup_token(client)
    test_db.execute("UPDATE employers SET verification='verified'")
    monkeypatch.setattr(listing_check, "llm_provider", lambda: (lambda p: '{"risk": 60, "flags": [], "reasons": ["The job description omits wage details."]}'))
    d = submit(client, h, draft(client, h, description="Help our masons build a house near the temple road.")).json()
    assert (d["status"], d["risk_score"], d["risk_reasons"]) == ("published", 0, [])
