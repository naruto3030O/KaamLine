"""Step 2: Self-hosted 11-language Text-to-Speech (TTS) server."""
import base64
import io
import os
import wave
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

app = FastAPI(title="Kaam Line Local TTS")

# Map 11 contract BCP-47 languages to Meta MMS-TTS ISO-639-3 codes.
MMS_LANG_MAP: dict[str, str] = {
    "hi-IN": "hin",
    "en-IN": "eng",
    "bn-IN": "ben",
    "ta-IN": "tam",
    "te-IN": "tel",
    "kn-IN": "kan",
    "ml-IN": "mal",
    "mr-IN": "mar",
    "gu-IN": "guj",
    "pa-IN": "pan",
    "od-IN": "ory",
}

_pipelines: dict[str, Any] = {}


class TtsRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    language_code: str = Field(default="hi-IN")
    speaker: str = Field(default="priya")


def map_mms_lang(bcp47: str) -> str:
    cleaned = (bcp47 or "").strip()
    return MMS_LANG_MAP.get(cleaned, "hin")


def pcm_to_wav_bytes(audio: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Encode a 1-D float32/int16 numpy array into 16-bit mono WAV bytes."""
    arr = np.asarray(audio).squeeze()
    if arr.dtype.kind == "f":
        arr = np.clip(arr, -1.0, 1.0)
        arr = (arr * 32767.0).astype(np.int16)
    elif arr.dtype != np.int16:
        arr = arr.astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(arr.tobytes())
    return buf.getvalue()


def synthesize_wav(text: str, language_code: str, speaker: str = "priya") -> tuple[bytes, int]:
    """Synthesize WAV bytes using local MMS-TTS (`facebook/mms-tts-<iso>`)."""
    iso = map_mms_lang(language_code)
    if iso not in _pipelines:
        from transformers import pipeline

        model_id = os.getenv("TTS_MODEL_ID") or f"facebook/mms-tts-{iso}"
        _pipelines[iso] = pipeline("text-to-speech", model=model_id)

    out = _pipelines[iso](text)
    sr = int(out.get("sampling_rate", 16000))
    return pcm_to_wav_bytes(out["audio"], sr), sr


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "backend": os.getenv("TTS_BACKEND", "mms"),
        "languages": list(MMS_LANG_MAP.keys()),
    }


@app.post("/tts")
def tts_json(payload: TtsRequest) -> dict[str, Any]:
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    wav_bytes, sr = synthesize_wav(text, payload.language_code, payload.speaker)
    return {
        "audio_base64": base64.b64encode(wav_bytes).decode("ascii"),
        "sample_rate": sr,
        "language": payload.language_code,
    }


@app.post("/tts/wav")
def tts_wav(payload: TtsRequest) -> Response:
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    wav_bytes, _ = synthesize_wav(text, payload.language_code, payload.speaker)
    return Response(content=wav_bytes, media_type="audio/wav")
