"""Unit tests for Step 1: Local STT server."""
from types import SimpleNamespace

from fastapi.testclient import TestClient

import stt_server


def test_health_and_language_mapping():
    assert stt_server.map_language_code("hi-IN") == "hi"
    assert stt_server.map_language_code("od-IN") == "or"
    assert stt_server.map_language_code("pa-IN") == "pa"

    with TestClient(stt_server.app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["ok"] is True


def test_stt_endpoint_with_mock_model(monkeypatch):
    calls = []

    class FakeModel:
        def transcribe(self, buf, language=None, initial_prompt=None, vad_filter=True):
            data = buf.read()
            calls.append({"bytes": len(data), "language": language, "prompt": initial_prompt})
            segs = [SimpleNamespace(text=" रामू "), SimpleNamespace(text="रामपुर से ")]
            return segs, SimpleNamespace(language=language)

    monkeypatch.setattr(stt_server, "get_model", lambda: FakeModel())

    with TestClient(stt_server.app) as client:
        r = client.post(
            "/stt",
            data={"language_code": "hi-IN"},
            files={"file": ("speech.webm", b"fake-webm-bytes", "audio/webm")},
        )
    assert r.status_code == 200
    body = r.json()
    assert body["transcript"] == "रामू रामपुर से"
    assert body["language"] == "hi"
    assert calls[0]["bytes"] == len(b"fake-webm-bytes")
    assert "mistri" in calls[0]["prompt"]


def test_stt_rejects_empty_audio():
    with TestClient(stt_server.app) as client:
        r = client.post(
            "/stt",
            data={"language_code": "en-IN"},
            files={"file": ("empty.webm", b"", "audio/webm")},
        )
    assert r.status_code == 400
