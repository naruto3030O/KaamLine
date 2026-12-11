"""Pre-warm backend/.tts_cache with fixed IVR prompts using local TTS server (port 8002)."""
import base64
import hashlib
import os
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import settings  # noqa: E402
from app.services.ivr import PROMPTS  # noqa: E402

CACHE_DIR = ROOT / "backend" / ".tts_cache"
TTS_URL = os.getenv("LOCAL_TTS_URL", "http://localhost:8002/tts")


def cache_key(text: str, lang: str, speaker: str = "priya") -> str:
    payload = f"{text}|{lang}|{speaker}|{settings.SARVAM_TTS_MODEL}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:24]


def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    warmed = 0
    for key, variants in PROMPTS.items():
        for lang, fmt in variants.items():
            if "{value}" in fmt:
                continue
            out_path = CACHE_DIR / f"{cache_key(fmt, lang)}.wav"
            if out_path.is_file():
                continue
            resp = httpx.post(
                TTS_URL,
                json={"text": fmt, "language_code": lang, "speaker": "priya"},
                timeout=30.0,
            )
            resp.raise_for_status()
            audio_b64 = resp.json()["audio_base64"]
            out_path.write_bytes(base64.b64decode(audio_b64))
            warmed += 1
            print(f"Cached {key} [{lang}] -> {out_path.name}")
    print(f"Done. Pre-warmed {warmed} audio files in {CACHE_DIR}")


if __name__ == "__main__":
    main()
