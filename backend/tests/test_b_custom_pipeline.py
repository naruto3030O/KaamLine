"""Step 4: Tests for SPEECH_MODE=custom routing and fallbacks in sarvam.py."""
import base64
from unittest.mock import MagicMock

from app.core.config import settings
from app.services import sarvam


def test_custom_mode_tts_caches_and_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(sarvam, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(settings, "SPEECH_MODE", "custom")

    fake_wav = b"RIFF....WAVEfmt "
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"audio_base64": base64.b64encode(fake_wav).decode()}

    calls = []

    def fake_post(url, **kwargs):
        calls.append(url)
        return mock_resp

    monkeypatch.setattr(sarvam.httpx, "post", fake_post)

    url1 = sarvam.tts("नमस्ते", "hi-IN")
    assert url1 is not None and url1.startswith("/api/phone/audio/")
    assert len(calls) == 1 and calls[0].endswith("/tts")

    # Second call hits disk cache
    assert sarvam.tts("नमस्ते", "hi-IN") == url1
    assert len(calls) == 1

    # Uncached prompt when local TTS is down -> returns None gracefully
    def boom(*a, **kw):
        raise RuntimeError("local tts down")

    monkeypatch.setattr(sarvam.httpx, "post", boom)
    assert sarvam.tts("दूसरा वाक्य", "hi-IN") is None


def test_custom_mode_stt_and_translate(monkeypatch):
    monkeypatch.setattr(settings, "SPEECH_MODE", "custom")

    mock_stt = MagicMock()
    mock_stt.raise_for_status.return_value = None
    mock_stt.json.return_value = {"transcript": "राजू कुमार"}
    monkeypatch.setattr(sarvam.httpx, "post", lambda *a, **kw: mock_stt)

    assert sarvam.stt(b"webm", lang="hi-IN") == "राजू कुमार"

    monkeypatch.setattr(sarvam.nlu, "translate_with_llm", lambda t, s, d: "Hello Raju")
    assert sarvam.translate_text("नमस्ते राजू", "hi-IN", "en-IN") == "Hello Raju"

    def boom(*a, **kw):
        raise RuntimeError("local stt down")

    monkeypatch.setattr(sarvam.httpx, "post", boom)
    assert sarvam.stt(b"webm", lang="hi-IN") == ""
