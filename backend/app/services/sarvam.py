"""Sarvam AI client (STT, TTS, Translate) with SHA-256 disk audio caching and mock fallback."""
import base64
import hashlib
import logging
from pathlib import Path

import httpx

from app.core.config import settings

log = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).resolve().parents[2] / ".tts_cache"
DEFAULT_SPEAKER = "priya"
SARVAM_BASE = "https://api.sarvam.ai"


def tts_cache_key(text: str, lang: str, speaker: str = DEFAULT_SPEAKER, model: str | None = None) -> str:
    """Deterministic SHA-256 cache key for (text, language, voice, model)."""
    m = model or settings.SARVAM_TTS_MODEL
    payload = f"{text}|{lang}|{speaker}|{m}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:24]


def get_cached_audio_path(key: str) -> Path | None:
    """Return path to cached WAV audio if present."""
    if not key.isalnum():
        return None
    p = CACHE_DIR / f"{key}.wav"
    return p if p.is_file() else None


def tts(text: str, lang: str, speaker: str = DEFAULT_SPEAKER) -> str | None:
    """Synthesize speech via Sarvam bulbul:v3 with disk caching.

    Returns relative `/api/phone/audio/<key>` URL when cached or synthesized,
    or `None` in mock mode / on failure (frontend falls back to Web Speech).
    """
    if not text.strip():
        return None

    key = tts_cache_key(text, lang, speaker, settings.SARVAM_TTS_MODEL)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out_path = CACHE_DIR / f"{key}.wav"
    if out_path.is_file():
        return f"/api/phone/audio/{key}"

    if settings.SPEECH_MODE != "sarvam" or not settings.SARVAM_API_KEY:
        return None

    try:
        resp = httpx.post(
            f"{SARVAM_BASE}/text-to-speech",
            headers={"api-subscription-key": settings.SARVAM_API_KEY},
            json={
                "text": text[:2500],
                "model": settings.SARVAM_TTS_MODEL,
                "target_language_code": lang,
                "speaker": speaker,
                "speech_sample_rate": 16000,
                "output_audio_codec": "wav",
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        audios = resp.json().get("audios") or []
        if not audios:
            return None
        audio_bytes = base64.b64decode(audios[0])
        out_path.write_bytes(audio_bytes)
        return f"/api/phone/audio/{key}"
    except Exception as exc:
        log.warning("Sarvam TTS fallback to browser voice: %s", exc)
        return None


def stt(audio_bytes: bytes, lang: str = "hi-IN", filename: str = "speech.webm", content_type: str = "audio/webm") -> str:
    """Transcribe short audio via Sarvam saaras:v3. Never persists audio to disk."""
    if not audio_bytes:
        return ""
    if settings.SPEECH_MODE != "sarvam" or not settings.SARVAM_API_KEY:
        return ""

    try:
        resp = httpx.post(
            f"{SARVAM_BASE}/speech-to-text",
            headers={"api-subscription-key": settings.SARVAM_API_KEY},
            data={
                "model": settings.SARVAM_STT_MODEL,
                "mode": "transcribe",
                "language_code": lang,
            },
            files={"file": (filename, audio_bytes, content_type)},
            timeout=20.0,
        )
        resp.raise_for_status()
        return str(resp.json().get("transcript", "")).strip()
    except Exception as exc:
        log.warning("Sarvam STT failed (falling back to retry/keypad): %s", exc)
        return ""


def translate_text(text: str, source_lang: str, target_lang: str) -> str:
    """Translate text via Sarvam Translate API. Returns original text on mock/error."""
    if not text.strip() or source_lang == target_lang:
        return text
    if settings.SPEECH_MODE != "sarvam" or not settings.SARVAM_API_KEY:
        return text

    try:
        resp = httpx.post(
            f"{SARVAM_BASE}/translate",
            headers={"api-subscription-key": settings.SARVAM_API_KEY},
            json={
                "input": text[:1000],
                "source_language_code": source_lang,
                "target_language_code": target_lang,
                "mode": "modern-colloquial",
            },
            timeout=15.0,
        )
        resp.raise_for_status()
        return str(resp.json().get("translated_text", text)).strip() or text
    except Exception as exc:
        log.warning("Sarvam translate failed: %s", exc)
        return text
