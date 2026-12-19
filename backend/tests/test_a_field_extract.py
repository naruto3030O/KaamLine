"""When the LLM is slow or unavailable, the address and name still come out without the words around them."""
from app.services import nlu


def test_address_from_a_repeated_hindi_sentence():
    said = "मैं मेरा गाँव साकेत में है। मेरा गाँव साकेत नई दिल्ली में है।"
    assert nlu.rule_clean_field(said, "address_text") == "साकेत नई दिल्ली"


def test_address_in_hinglish_and_english():
    assert nlu.rule_clean_field("main Rampur gaon mein rehta hoon", "address_text") == "Rampur"
    assert nlu.rule_clean_field("I live in Saket, New Delhi", "address_text") == "Saket New Delhi"


def test_name():
    assert nlu.rule_clean_field("मेरा नाम राहुल कुमार है", "name") == "राहुल कुमार"
    assert nlu.rule_clean_field("my name is Pooja", "name") == "Pooja"


def test_extraction_falls_back_to_the_rule_when_the_llm_fails(monkeypatch):
    def boom(*a, **k):
        raise TimeoutError("slow")
    monkeypatch.setattr(nlu, "_llm_generate", boom)
    assert nlu.extract_field_value("मेरा गाँव साकेत नई दिल्ली में है", "address_text") == "साकेत नई दिल्ली"


def test_gpt_oss_is_asked_to_think_briefly(monkeypatch):
    sent = {}

    class R:
        def raise_for_status(self): ...
        def json(self): return {"choices": [{"message": {"content": "ok"}}]}

    def fake_post(url, headers=None, json=None, timeout=None):
        sent.update(json)
        return R()
    monkeypatch.setattr(nlu.httpx, "post", fake_post)
    nlu._openai_chat("u", "k", "openai/gpt-oss-120b", "hi", json_mode=False, timeout=5)
    assert sent["reasoning_effort"] == "low"
    sent.clear()
    nlu._openai_chat("u", "k", "qwen/qwen2.5-72b-instruct", "hi", json_mode=False, timeout=5)
    assert "reasoning_effort" not in sent
