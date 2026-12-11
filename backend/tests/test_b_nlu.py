"""Step 3: Guardrailed NLU & Q&A unit tests."""
import json
from unittest.mock import MagicMock

from app.services import nlu


def test_extract_registration_slots_filters_and_validates(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "response": json.dumps(
            {
                "name": " Raju Kumar ",
                "address_text": "Rampur",
                "categories": ["construction", "invalid_cat", "farm", "construction"],
                "min_daily_wage": 500,
            }
        )
    }
    monkeypatch.setattr(nlu.httpx, "post", lambda *a, **kw: mock_resp)

    slots = nlu.extract_registration_slots("Main Raju hoon Rampur se mistri 500 rupaye", "hi-IN")
    assert slots == {
        "name": "Raju Kumar",
        "address_text": "Rampur",
        "categories": ["construction", "farm"],
        "min_daily_wage": 500,
    }


def test_nlu_graceful_fallback_on_error(monkeypatch):
    def boom(*a, **kw):
        raise RuntimeError("ollama down")

    monkeypatch.setattr(nlu.httpx, "post", boom)

    assert nlu.extract_registration_slots("hello", "en-IN") == {}
    assert nlu.answer_worker_question("Is this free?", "en-IN") is None
    assert nlu.translate_with_llm("Namaste", "hi-IN", "en-IN") == "Namaste"


def test_answer_worker_question_success(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"response": "Yes, Kaam Line is 100% free for workers."}
    monkeypatch.setattr(nlu.httpx, "post", lambda *a, **kw: mock_resp)

    ans = nlu.answer_worker_question("Do I have to pay?", "en-IN", "consent")
    assert "free" in ans.lower()


def test_nvidia_nim_routing(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test-123")
    monkeypatch.setenv("NVIDIA_LLM_MODEL", "qwen/qwen2.5-72b-instruct")

    captured = []
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({"name": "Asha", "categories": ["farm"], "min_daily_wage": 350})
                }
            }
        ]
    }

    def fake_post(url, **kwargs):
        captured.append((url, kwargs))
        return mock_resp

    monkeypatch.setattr(nlu.httpx, "post", fake_post)

    slots = nlu.extract_registration_slots("Main Asha kheti ka kaam 350", "hi-IN")
    assert slots == {"name": "Asha", "categories": ["farm"], "min_daily_wage": 350}
    assert captured[0][0] == nlu.NVIDIA_CHAT_URL
    assert captured[0][1]["headers"]["Authorization"] == "Bearer nvapi-test-123"
    assert captured[0][1]["json"]["model"] == "qwen/qwen2.5-72b-instruct"


def test_groq_routing(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test-123")
    monkeypatch.setenv("GROQ_LLM_MODEL", "openai/gpt-oss-120b")

    captured = []
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({"name": "Raju", "categories": ["construction"], "min_daily_wage": 500})
                }
            }
        ]
    }

    def fake_post(url, **kwargs):
        captured.append((url, kwargs))
        return mock_resp

    monkeypatch.setattr(nlu.httpx, "post", fake_post)

    slots = nlu.extract_registration_slots("Main Raju mistri 500", "hi-IN")
    assert slots == {"name": "Raju", "categories": ["construction"], "min_daily_wage": 500}
    assert captured[0][0] == nlu.GROQ_CHAT_URL
    assert captured[0][1]["headers"]["Authorization"] == "Bearer gsk-test-123"
    assert captured[0][1]["json"]["model"] == "openai/gpt-oss-120b"


def test_rank_jobs_extract_prefs_and_classify_complaint(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test-123")

    def fake_llm(prompt: str, *, json_mode: bool = False, timeout: float = 8.0) -> str:
        if "Rank the jobs" in prompt:
            return json.dumps({
                "ranked": [
                    {"job_code": "6199", "pitch": "यह काम आपके 600 रुपये और 8 घंटे के हिसाब से सबसे सही है।"},
                    {"job_code": "6102", "pitch": "यह भी आपके पास का काम है।"},
                ]
            })
        if "job preferences" in prompt:
            return json.dumps({
                "categories": ["plumbing"],
                "min_daily_wage": 600,
                "daily_hours": 8,
                "weekly_days": 6,
                "summary": "आप 8 घंटे प्लंबिंग का काम 600 रुपये रोज़ पर चाहते हैं।",
            })
        return json.dumps({
            "outcome": "paid_less",
            "summary": "Employer paid 300 instead of 500",
            "reply": "माफ कीजिए, आपकी कम वेतन की शिकायत दर्ज कर ली गई है।",
        })

    monkeypatch.setattr(nlu, "_llm_generate", fake_llm)

    ranked = nlu.rank_jobs_for_worker(
        [
            {"job_code": "6102", "title": "Helper", "daily_wage": 500},
            {"job_code": "6199", "title": "Plumber", "daily_wage": 600},
        ],
        {"categories": ["plumbing"], "min_daily_wage": 600},
        "hi-IN",
    )
    assert ranked[0]["job_code"] == "6199"
    assert "600" in ranked[0]["ai_pitch"]

    prefs = nlu.extract_work_preferences("मुझे 8 घंटे प्लंबिंग का काम 600 रुपये रोज़ पर चाहिए", "hi-IN")
    assert prefs["categories"] == ["plumbing"]
    assert prefs["min_daily_wage"] == 600
    assert prefs["daily_hours"] == 8
    assert prefs["weekly_days"] == 6

    comp = nlu.classify_complaint("ठेकेदार ने 500 की जगह सिर्फ 300 रुपये दिए", "hi-IN")
    assert comp["outcome"] == "paid_less"
    assert "शिकायत" in comp["reply"]
