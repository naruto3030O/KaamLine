"""Step 1: Self-hosted Speech-to-Text (STT) server using faster-whisper."""
import io
import os
import time
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

app = FastAPI(title="Kaam Line Local STT")

LANG_MAP: dict[str, str] = {
    "hi-IN": "hi",
    "en-IN": "en",
    "bn-IN": "bn",
    "ta-IN": "ta",
    "te-IN": "te",
    "kn-IN": "kn",
    "ml-IN": "ml",
    "mr-IN": "mr",
    "gu-IN": "gu",
    "pa-IN": "pa",
    "od-IN": "or",
}

DEFAULT_INITIAL_PROMPT = (
    "Rampur, Sitapur, Bazaar Town, mistri, beldar, mazdoor, kheti, silai, "
    "bijli, plumbing, delivery, driving, rupaye, Kaam Line."
)

_model: Any = None


def map_language_code(bcp47: str) -> str:
    """Convert BCP-47 tag (e.g. hi-IN, od-IN) to Whisper ISO-639-1 code."""
    cleaned = (bcp47 or "").strip()
    if cleaned in LANG_MAP:
        return LANG_MAP[cleaned]
    if "-" in cleaned:
        return cleaned.split("-", 1)[0].lower()
    return cleaned.lower() or "hi"


def get_model() -> Any:
    """Lazy-load WhisperModel so startup is instant and tests can inject a mock."""
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        model_size = os.getenv("WHISPER_MODEL", "small")
        device = os.getenv("WHISPER_DEVICE", "cpu")
        compute_type = os.getenv("WHISPER_COMPUTE", "int8")
        _model = WhisperModel(model_size, device=device, compute_type=compute_type)
    return _model


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "model": os.getenv("WHISPER_MODEL", "small")}


@app.post("/stt")
async def transcribe(
    file: UploadFile = File(...),
    language_code: str = Form(default="hi-IN"),
) -> dict[str, Any]:
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file")

    lang = map_language_code(language_code)
    t0 = time.perf_counter()

    # Keep audio strictly in memory (never written to disk).
    buf = io.BytesIO(audio_bytes)
    model = get_model()
    segments, info = model.transcribe(
        buf,
        language=lang,
        initial_prompt=DEFAULT_INITIAL_PROMPT,
        vad_filter=True,
    )
    transcript = " ".join(seg.text.strip() for seg in segments).strip()
    duration_ms = int((time.perf_counter() - t0) * 1000)

    return {
        "transcript": transcript,
        "language": getattr(info, "language", lang) or lang,
        "duration_ms": duration_ms,
    }
