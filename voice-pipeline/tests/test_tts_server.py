"""Unit tests for Step 2: Local TTS server."""
import base64

import numpy as np
from fastapi.testclient import TestClient

import tts_server


def test_tts_health_and_all_11_languages():
    assert len(tts_server.MMS_LANG_MAP) == 11
    assert tts_server.map_mms_lang("hi-IN") == "hin"
    assert tts_server.map_mms_lang("od-IN") == "ory"
    assert tts_server.map_mms_lang("pa-IN") == "pan"

    with TestClient(tts_server.app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert len(r.json()["languages"]) == 11


def test_tts_endpoints_with_mock_synthesizer(monkeypatch):
    fake_pcm = np.zeros(1600, dtype=np.float32)
    fake_wav = tts_server.pcm_to_wav_bytes(fake_pcm, 16000)
    assert fake_wav.startswith(b"RIFF")

    monkeypatch.setattr(tts_server, "synthesize_wav", lambda text, lang, speaker="priya": (fake_wav, 16000))

    with TestClient(tts_server.app) as client:
        r_json = client.post("/tts", json={"text": "नमस्ते", "language_code": "hi-IN"})
        assert r_json.status_code == 200
        body = r_json.json()
        assert base64.b64decode(body["audio_base64"]) == fake_wav
        assert body["sample_rate"] == 16000

        r_wav = client.post("/tts/wav", json={"text": "Hello", "language_code": "en-IN"})
        assert r_wav.status_code == 200
        assert r_wav.headers["content-type"] == "audio/wav"
        assert r_wav.content == fake_wav
