"""Speech & translation router supporting mock, Sarvam AI, and custom self-hosted models."""
import base64
import hashlib
import logging
import os
from pathlib import Path

import httpx

from app.core.config import settings
from app.services import nlu

log = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).resolve().parents[2] / ".tts_cache"
DEFAULT_SPEAKER = "priya"
SARVAM_BASE = "https://api.sarvam.ai"

V4_SPEAKERS_BY_LANG = {
    "hi-IN": "ishita_enhi_customer_expressive",
    "en-IN": "simran_en_customer",
    "bn-IN": "roopa_bn_conversational",
    "gu-IN": "pooja_gu_customer",
    "kn-IN": "chaitra_kn_conversation",
    "mr-IN": "ishita_mr_conversational",
    "pa-IN": "anand_pa_customer",
    "ta-IN": "aravind_ta_ads",
    "te-IN": "kavitha_te_conversation",
}


def _resolve_tts_voice(lang: str, speaker: str) -> tuple[str, str]:
    """Choose the expressive v4-flash persona for `lang`, falling back to v3 for unsupported v4 languages."""
    model = settings.SARVAM_TTS_MODEL
    if "v4" in model:
        if speaker == DEFAULT_SPEAKER:
            v4_sp = V4_SPEAKERS_BY_LANG.get(lang)
            if v4_sp:
                return model, v4_sp
            return "bulbul:v3", DEFAULT_SPEAKER
        return model, speaker
    return model, speaker


def tts_cache_key(text: str, lang: str, speaker: str = DEFAULT_SPEAKER, model: str | None = None) -> str:
    """Deterministic SHA-256 cache key for (text, language, voice, model)."""
    m = model or settings.SARVAM_TTS_MODEL
    payload = f"{text}|{lang}|{speaker}|{m}|stable_v2".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:24]


def get_cached_audio_path(key: str) -> Path | None:
    """Return path to cached WAV audio if present."""
    if not key.isalnum():
        return None
    p = CACHE_DIR / f"{key}.wav"
    return p if p.is_file() else None


def tts(text: str, lang: str, speaker: str = DEFAULT_SPEAKER) -> str | None:
    """Synthesize speech via Sarvam or custom local TTS with shared disk caching.

    Returns `/api/phone/audio/<key>` when cached or synthesized, or `None` on mock/failure.
    """
    if not text.strip():
        return None

    effective_model, effective_speaker = _resolve_tts_voice(lang, speaker)
    key = tts_cache_key(text, lang, effective_speaker, effective_model)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out_path = CACHE_DIR / f"{key}.wav"
    if out_path.is_file():
        return f"/api/phone/audio/{key}"

    if settings.SPEECH_MODE == "custom":
        local_tts = os.getenv("LOCAL_TTS_URL", "http://localhost:8002/tts")
        try:
            resp = httpx.post(
                local_tts,
                json={"text": text[:2500], "language_code": lang, "speaker": effective_speaker},
                timeout=20.0,
            )
            resp.raise_for_status()
            audio_b64 = resp.json().get("audio_base64")
            if not audio_b64:
                return None
            out_path.write_bytes(base64.b64decode(audio_b64))
            return f"/api/phone/audio/{key}"
        except Exception as exc:
            log.warning("Custom TTS fallback to browser voice: %s", exc)
            return None

    if settings.SPEECH_MODE != "sarvam" or not settings.SARVAM_API_KEY:
        return None

    attempts = [(effective_model, effective_speaker)]
    if effective_model != "bulbul:v3" or effective_speaker != DEFAULT_SPEAKER:
        attempts.append(("bulbul:v3", DEFAULT_SPEAKER))

    for attempt_model, attempt_speaker in attempts:
        try:
            tts_payload: dict = {
                "text": text[:2500],
                "model": attempt_model,
                "target_language_code": lang,
                "speaker": attempt_speaker,
                "speech_sample_rate": 16000,
                "output_audio_codec": "wav",
                "temperature": 0.25,
                "pace": 0.98,
            }
            if "v4" in attempt_model:
                tts_payload["pitch"] = 0.0
            resp = httpx.post(
                f"{SARVAM_BASE}/text-to-speech",
                headers={"api-subscription-key": settings.SARVAM_API_KEY},
                json=tts_payload,
                timeout=15.0,
            )
            resp.raise_for_status()
            audios = resp.json().get("audios") or []
            if not audios:
                continue
            audio_bytes = base64.b64decode(audios[0])
            out_path.write_bytes(audio_bytes)
            return f"/api/phone/audio/{key}"
        except Exception as exc:
            log.warning("Sarvam TTS attempt (%s/%s) failed: %s", attempt_model, attempt_speaker, exc)
    return None


def tts_joined(parts: list[tuple[str, str]]) -> str | None:
    """One clip from several sentences, each spoken by its own language's voice (the language menu:
    Hindi in Hindi, English in English, Punjabi in Punjabi, Kannada in Kannada). Added by A, by agreement.

    Every part is made (and cached) by `tts`, then the WAVs are joined. If any part has no audio, returns None
    and the phone falls back to the browser voice."""
    import wave

    paths = []
    for text, lang in parts:
        url = tts(text, lang)
        p = get_cached_audio_path(url.rsplit("/", 1)[-1]) if url else None
        if p is None:
            return None
        paths.append(p)
    key = hashlib.sha256("||".join(p.stem for p in paths).encode()).hexdigest()[:24]
    out_path = CACHE_DIR / f"{key}.wav"
    if out_path.is_file():
        return f"/api/phone/audio/{key}"
    try:
        frames, params = [], None
        for p in paths:
            with wave.open(str(p), "rb") as w:
                cur = (w.getnchannels(), w.getsampwidth(), w.getframerate())
                if params is None:
                    params = cur
                elif cur != params:
                    return None
                frames.append(w.readframes(w.getnframes()))
                frames.append(b"\x00" * int(params[2] * 0.35) * params[1] * params[0])  # short pause
        with wave.open(str(out_path), "wb") as out:
            out.setnchannels(params[0])
            out.setsampwidth(params[1])
            out.setframerate(params[2])
            out.writeframes(b"".join(frames))
        return f"/api/phone/audio/{key}"
    except Exception as exc:
        log.warning("Could not join TTS clips: %s", exc)
        return None


def stream_tts_chunks(text: str, lang: str, speaker: str = DEFAULT_SPEAKER):
    """Stream MP3 audio chunks from Sarvam HTTP streaming endpoint for low-latency playback."""
    if not text.strip() or settings.SPEECH_MODE != "sarvam" or not settings.SARVAM_API_KEY:
        return
    effective_model, effective_speaker = _resolve_tts_voice(lang, speaker)
    tts_payload: dict = {
        "text": text[:3500],
        "model": effective_model,
        "target_language_code": lang,
        "speaker": effective_speaker,
        "speech_sample_rate": 16000,
        "output_audio_codec": "mp3",
        "temperature": 0.25,
        "pace": 0.98,
    }
    if "v4" in effective_model:
        tts_payload["pitch"] = 0.0
    with httpx.stream(
        "POST",
        f"{SARVAM_BASE}/text-to-speech/stream",
        headers={"api-subscription-key": settings.SARVAM_API_KEY},
        json=tts_payload,
        timeout=20.0,
    ) as resp:
        resp.raise_for_status()
        for chunk in resp.iter_bytes(chunk_size=4096):
            if chunk:
                yield chunk


def stt(audio_bytes: bytes, lang: str = "hi-IN", filename: str = "speech.webm", content_type: str = "audio/webm") -> str:
    """Transcribe short audio via Sarvam or custom local STT. Never persists audio to disk."""
    if not audio_bytes:
        return ""
    clean_ct = content_type.split(";", 1)[0].strip() or "audio/webm"

    if settings.SPEECH_MODE == "custom":
        local_stt = os.getenv("LOCAL_STT_URL", "http://localhost:8001/stt")
        try:
            resp = httpx.post(
                local_stt,
                data={"language_code": lang},
                files={"file": (filename, audio_bytes, clean_ct)},
                timeout=25.0,
            )
            resp.raise_for_status()
            return str(resp.json().get("transcript", "")).strip()
        except Exception as exc:
            log.warning("Custom STT failed (falling back to retry/keypad): %s", exc)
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
            files={"file": (filename, audio_bytes, clean_ct)},
            timeout=20.0,
        )
        if isinstance(resp.status_code, int) and resp.status_code >= 400:
            log.warning("Sarvam STT HTTP %s: %s", resp.status_code, resp.text)
            return ""
        resp.raise_for_status()
        return str(resp.json().get("transcript", "")).strip()
    except Exception as exc:
        log.warning("Sarvam STT failed (falling back to retry/keypad): %s", exc)
        return ""


def translate_text(text: str, source_lang: str, target_lang: str) -> str:
    """Translate text via custom local LLM or Sarvam Translate API."""
    if not text.strip() or source_lang == target_lang:
        return text

    if settings.SPEECH_MODE == "custom":
        return nlu.translate_with_llm(text, source_lang, target_lang)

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


def prewarm_static_prompts(prompts: dict[str, dict[str, str]]) -> int:
    """Pre-synthesize and disk-cache static IVR prompts that contain no placeholders."""
    warmed = 0
    for texts in prompts.values():
        for lang, body in texts.items():
            if "{" in body:
                continue
            if tts(body, lang):
                warmed += 1
    return warmed
