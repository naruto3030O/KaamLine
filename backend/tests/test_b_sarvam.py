"""Milestone B4: Sarvam AI service (STT, TTS with disk cache, Translate, and fallbacks)."""
import base64
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.services import sarvam
from tests.conftest import TEST_DB


@pytest.fixture()
def client(test_db):
    u = make_url(settings.DATABASE_URL).set(database=TEST_DB)
    engine = create_engine(u, pool_pre_ping=True)
    SessionTesting = sessionmaker(bind=engine, expire_on_commit=False)

    def _override_db():
        db = SessionTesting()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    engine.dispose()


def test_tts_cache_and_audio_endpoint(client, tmp_path, monkeypatch):
    monkeypatch.setattr(sarvam, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(settings, "SPEECH_MODE", "sarvam")
    monkeypatch.setattr(settings, "SARVAM_API_KEY", "test-key")

    fake_wav = b"RIFF....WAVEfmt "
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"audios": [base64.b64encode(fake_wav).decode()]}
    mock_resp.raise_for_status.return_value = None

    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return mock_resp

    monkeypatch.setattr(sarvam.httpx, "post", fake_post)

    # First call hits Sarvam and caches to disk
    url1 = sarvam.tts("नमस्ते", "hi-IN")
    assert url1 is not None and url1.startswith("/api/phone/audio/")
    assert len(calls) == 1
    assert calls[0][1]["headers"]["api-subscription-key"] == "test-key"

    # Second call hits disk cache (no HTTP call)
    url2 = sarvam.tts("नमस्ते", "hi-IN")
    assert url2 == url1
    assert len(calls) == 1

    # Audio endpoint serves cached WAV
    r = client.get(url1, headers={"X-Sim-Key": settings.SIMULATOR_KEY})
    assert r.status_code == 200
    assert r.content == fake_wav


def test_sarvam_stt_and_fallback(client, monkeypatch):
    monkeypatch.setattr(settings, "SPEECH_MODE", "sarvam")
    monkeypatch.setattr(settings, "SARVAM_API_KEY", "test-key")

    mock_resp = MagicMock()
    mock_resp.json.return_value = {"transcript": "रामू किसान"}
    mock_resp.raise_for_status.return_value = None
    monkeypatch.setattr(sarvam.httpx, "post", lambda *a, **kw: mock_resp)

    assert sarvam.stt(b"webm-bytes", lang="hi-IN") == "रामू किसान"

    # Network failure falls back gracefully to empty string (never crashes call)
    def boom(*a, **kw):
        raise RuntimeError("network down")

    monkeypatch.setattr(sarvam.httpx, "post", boom)
    assert sarvam.stt(b"webm-bytes", lang="hi-IN") == ""
    assert sarvam.tts("uncached prompt", "hi-IN") is None
