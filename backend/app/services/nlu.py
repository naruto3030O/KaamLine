"""Step 3: Guardrailed NLU & Q&A engine supporting NVIDIA NIM API or local Ollama LLM."""
import json
import logging
import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env", override=False)

log = logging.getLogger(__name__)

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
NVIDIA_CHAT_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
DEFAULT_NVIDIA_MODEL = "qwen/qwen2.5-72b-instruct"

VALID_CATEGORIES = {
    "farm",
    "construction",
    "factory",
    "shop",
    "delivery",
    "driving",
    "electrical",
    "plumbing",
    "tailoring",
    "domestic",
    "other",
}


def _openai_chat(url: str, api_key: str, model: str, prompt: str, *, json_mode: bool, timeout: float, max_tokens: int | None = None) -> str:
    tokens = max_tokens if max_tokens is not None else (2048 if json_mode else 450)
    payload: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "max_tokens": tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    if "gpt-oss" in model:
        # A reasoning model: keep its thinking short so answers come back within the call's few seconds and use
        # fewer tokens of the per-minute limit (2026-12-19, A by agreement).
        payload["reasoning_effort"] = "low"
    resp = httpx.post(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
        json=payload,
        timeout=timeout,
    )
    resp.raise_for_status()
    choices = resp.json().get("choices") or []
    if not choices:
        return ""
    return str(choices[0].get("message", {}).get("content", "")).strip()


def _llm_generate(prompt: str, *, json_mode: bool = False, timeout: float = 4.5, max_tokens: int | None = None) -> str:
    """Call Groq when GROQ_API_KEY is set, NVIDIA NIM if NVIDIA_API_KEY is set, else local Ollama."""
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        model = os.getenv("GROQ_LLM_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
        return _openai_chat(GROQ_CHAT_URL, groq_key, model, prompt, json_mode=json_mode, timeout=timeout, max_tokens=max_tokens)

    nvidia_key = os.getenv("NVIDIA_API_KEY", "").strip()
    if nvidia_key:
        model = os.getenv("NVIDIA_LLM_MODEL", DEFAULT_NVIDIA_MODEL).strip() or DEFAULT_NVIDIA_MODEL
        return _openai_chat(NVIDIA_CHAT_URL, nvidia_key, model, prompt, json_mode=json_mode, timeout=timeout, max_tokens=max_tokens)

    url = os.getenv("LOCAL_LLM_URL", "http://localhost:11434/api/generate")
    model = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:3b")
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
    }
    if json_mode:
        payload["format"] = "json"
    resp = httpx.post(url, json=payload, timeout=timeout)
    resp.raise_for_status()
    return str(resp.json().get("response", "")).strip()


def extract_registration_slots(text: str, lang: str = "hi-IN") -> dict[str, Any]:
    """Extract structured registration fields from natural speech.

    Never mutates the database directly; caller must confirm with the worker.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return {}

    prompt = (
        "Extract worker registration fields from this utterance as JSON with keys: "
        'name (string or null), address_text (string or null), '
        f'categories (array from {sorted(VALID_CATEGORIES)}), '
        "min_daily_wage (integer rupees/day or null). "
        f"Language: {lang}. Utterance: {cleaned!r}"
    )

    try:
        raw = _llm_generate(prompt, json_mode=True)
        data = json.loads(raw)
        if not isinstance(data, dict):
            return {}
    except Exception as exc:
        log.warning("NLU slot extraction fallback: %s", exc)
        return {}

    result: dict[str, Any] = {}
    if isinstance(data.get("name"), str) and data["name"].strip():
        result["name"] = data["name"].strip()
    if isinstance(data.get("address_text"), str) and data["address_text"].strip():
        result["address_text"] = data["address_text"].strip()
    if isinstance(data.get("categories"), list):
        cats = [c for c in data["categories"] if isinstance(c, str) and c in VALID_CATEGORIES]
        if cats:
            result["categories"] = list(dict.fromkeys(cats))
    wage = data.get("min_daily_wage")
    if isinstance(wage, (int, float)) and int(wage) >= 0:
        result["min_daily_wage"] = int(wage)

    if isinstance(data.get("wants_to_learn"), bool):
        result["wants_to_learn"] = data["wants_to_learn"]
    if isinstance(data.get("needs_guidance"), bool):
        result["needs_guidance"] = data["needs_guidance"]
    if isinstance(data.get("education"), str) and data["education"] in {"8th", "10th", "12th", "iti_diploma", "graduate"}:
        result["education"] = data["education"]
    if isinstance(data.get("suggested_groups"), list):
        sg = [str(int(x)) for x in data["suggested_groups"] if isinstance(x, (int, float)) or (isinstance(x, str) and x.isdigit())]
        sg = [g for g in sg if g in {"1", "2", "3", "4", "5", "6", "7", "8"}]
        if sg:
            result["suggested_groups"] = list(dict.fromkeys(sg))[:4]
    return result


def answer_worker_question(question: str, lang: str = "hi-IN", current_step: str = "") -> str | None:
    """Answer a short clarifying question in `lang` without bypassing IVR rules."""
    cleaned = (question or "").strip()
    if not cleaned:
        return None

    prompt = (
        f"You are a professional, domain-locked helpline executive for Kaam Line. "
        f"Reply in language {lang} using 'आप' respectfully, 1 to 2 short spoken sentences max, no markdown/bullets. "
        "ONLY answer questions about Kaam Line jobs, registration, wages, or scam safety. "
        "If the question is off-topic, politely say you only assist with Kaam Line jobs and redirect. "
        "Write Hindi/regional words in native script and English words in Latin script. "
        f"Always remind if relevant: Kaam Line never asks for money, OTP, UPI PIN, or Aadhaar. "
        f"Current step: {current_step}. Question: {cleaned!r}"
    )
    try:
        ans = _llm_generate(prompt, json_mode=False)
        return ans or None
    except Exception as exc:
        log.warning("NLU Q&A fallback: %s", exc)
        return None


_TRANSLATIONS: dict[tuple[str, str, str], str] = {}   # the IVR repeats the same sentences; translate each once


def _keep_name(out: str) -> str:
    """Translators often turn the name 'काम लाइन' into 'Work line'; keep the service's name."""
    import re as _re

    return _re.sub(r"\b(?:work|kaam|kam)\s*line\b", "Kaam Line", out, flags=_re.IGNORECASE)


def _sarvam_translate(text: str, source_lang: str, target_lang: str) -> str:
    """Sarvam's translation API (built for Indian languages, no tight per-minute limit). Long text goes in parts."""
    from app.core.config import settings

    if settings.SPEECH_MODE != "sarvam" or not settings.SARVAM_API_KEY:
        return ""
    parts, cur = [], ""
    for piece in text.replace("। ", "।\n").replace(". ", ".\n").split("\n"):
        if cur and len(cur) + len(piece) + 1 > 900:
            parts.append(cur)
            cur = piece
        else:
            cur = f"{cur} {piece}".strip()
    if cur:
        parts.append(cur)
    out = []
    for part in parts:
        resp = httpx.post(
            "https://api.sarvam.ai/translate",
            headers={"api-subscription-key": settings.SARVAM_API_KEY},
            json={"input": part[:1000], "source_language_code": source_lang, "target_language_code": target_lang,
                  "model": "mayura:v1"},
            timeout=15.0,
        )
        resp.raise_for_status()
        out.append(str(resp.json().get("translated_text") or "").strip())
    return " ".join(o for o in out if o)


def translate_with_llm(text: str, source_lang: str, target_lang: str) -> str:
    """Translate text for the simulator's English panel; returns the original text if every route fails.

    Order: cache, Sarvam's translation API, then the LLM. (2026-12-19, A by agreement: the LLM alone hit Groq's
    per-minute token limit during a call, so many lines came back untranslated.)"""
    if not text.strip() or source_lang == target_lang:
        return text
    key = (text, source_lang, target_lang)
    if key in _TRANSLATIONS:
        return _TRANSLATIONS[key]
    out = ""
    try:
        out = _sarvam_translate(text, source_lang, target_lang)
    except Exception as exc:
        log.warning("Sarvam translate failed, trying the LLM: %s", exc)
    if not out:
        prompt = (
            f"Translate from {source_lang} to {target_lang}. Return ONLY the full translated text, nothing else. "
            "Translate every sentence; do not shorten or summarise. Keep the service name \"Kaam Line\" "
            "(काम लाइन) as \"Kaam Line\", and keep scheme names, numbers, codes and web links exactly as written: "
            f"{text!r}"
        )
        try:
            # Room for long SMS, but sized to the text: Groq counts the requested budget against a per-minute limit.
            out = _llm_generate(prompt, json_mode=False, timeout=20.0, max_tokens=min(4096, 600 + 3 * len(text)))
        except Exception as exc:
            log.warning("NLU translate fallback: %s", exc)
            return text
    if not out:
        return text
    out = _keep_name(out)
    if len(_TRANSLATIONS) > 2000:
        _TRANSLATIONS.clear()
    _TRANSLATIONS[key] = out
    return out


def extract_field_value(text: str, field: str, lang: str = "hi-IN") -> str:
    """Extract and phonetically clean a single field (`name` or `address_text`) from STT speech."""
    cleaned = (text or "").strip()
    if not cleaned:
        return cleaned
    fillers = {"mera", "naam", "hai", "my", "name", "is", "main", "rehta", "hoon", "मेरा", "नाम", "है", "मैं", "रहता", "हूँ"}
    words = cleaned.split()
    if len(words) <= 2 and not any(w.lower().strip(".,।") in fillers for w in words):
        return cleaned
    label = "person's full name" if field == "name" else "village, area, and district/city"
    prompt = (
        f"The following text came from speech-to-text (STT) and may have phonetic mishearings or spelling errors: {cleaned!r}. "
        f"Infer and extract ONLY the corrected {label}. "
        "Return just the clean value with no extra words, quotes, or punctuation. "
        f"Keep the original script ({lang})."
    )
    try:
        out = _llm_generate(prompt, json_mode=False, timeout=8.0)
        return out.strip().strip('"\'।.') or rule_clean_field(cleaned, field)
    except Exception as exc:
        log.warning("NLU field extraction fallback: %s", exc)
        return rule_clean_field(cleaned, field)


# Words that wrap a name or a place in speech ("मेरा गाँव साकेत में है", "I live in Saket"), dropped by the rule
# fallback when the LLM is slow or unavailable (2026-12-19, A by agreement). Place names themselves are kept.
_FILLER_WORDS = {
    "मैं", "मै", "मेरा", "मेरी", "मेरे", "हम", "हमारा", "हमारी", "गाँव", "गांव", "गाव", "इलाका", "इलाके", "इलाक़ा",
    "शहर", "जिला", "ज़िला", "नाम", "है", "हैं", "हूँ", "हूं", "हु", "में", "मे", "रहता", "रहती", "रहते", "रहने",
    "वाला", "वाली", "वाले", "का", "की", "के", "से", "पर", "जी", "तो", "और",
    "main", "mai", "mera", "meri", "mere", "gaon", "gaanv", "naam", "hai", "hoon", "hun", "hu", "mein", "me", "rehta",
    "rehti", "rehne", "wala", "wali", "ka", "ki", "ke", "se",
    "i", "am", "my", "name", "is", "live", "living", "in", "from", "village", "area", "the", "at", "stay",
}


def rule_clean_field(text: str, field: str) -> str:
    """Best-effort value without the LLM: the last thing said (people often repeat and correct themselves),
    without the filler words around it. Falls back to the original text if nothing is left."""
    import re as _re

    sentences = [s.strip() for s in _re.split(r"[।.!?\n]+", text) if s.strip()]
    if not sentences:
        return text.strip()
    words = [w.strip(",;:'\"") for w in sentences[-1].split()]
    kept = [w for w in words if w and w.lower() not in _FILLER_WORDS]
    value = " ".join(kept).strip()
    return value or text.strip()


def format_job_pitch(job: dict[str, Any], lang: str = "hi-IN") -> str:
    """Turn a job record into a natural, polite 1-sentence helpline description."""
    title = str(job.get("title") or "Helper")
    wage = job.get("daily_wage") or 0
    pay_unit = str(job.get("pay_unit") or "day")
    monthly = job.get("monthly_salary")
    pay_cycle = str(job.get("pay_cycle") or "daily")
    job_length = str(job.get("job_length") or "short")
    training_given = bool(job.get("training_given"))
    code = str(job.get("job_code") or "")
    if pay_unit == "month" and monthly:
        pay_str_hi = f"{monthly} रुपये महीना"
        pay_str_en = f"{monthly} rupees a month"
    else:
        pay_str_hi = f"{wage} रुपये प्रतिदिन"
        pay_str_en = f"{wage} rupees per day"
    extras_hi, extras_en = [], []
    if job_length == "long_term":
        extras_hi.append("लंबा काम")
        extras_en.append("long-term")
    elif job_length == "seasonal":
        extras_hi.append("मौसमी काम")
        extras_en.append("seasonal")
    if training_given:
        extras_hi.append("ट्रेनिंग मिलेगी")
        extras_en.append("training given")
    extra_hi = (" (" + ", ".join(extras_hi) + ")") if extras_hi else ""
    extra_en = (" (" + ", ".join(extras_en) + ")") if extras_en else ""
    fallback = (
        f"आपके लिए {title} का काम उपलब्ध है, जिसमें {pay_str_hi} मिलेंगे{extra_hi}। काम कोड {code} है।"
        if lang == "hi-IN"
        else f"We have a {title} job paying {pay_str_en}{extra_en}, job code {code}."
    )
    prompt = (
        f"You are a polite Indian job helpline executive speaking in {lang}. "
        "Describe this job in ONE natural, respectful spoken sentence (mention role, pay as offered per day or per month, job length if long-term/seasonal, and training if given; "
        "write Hindi in Devanagari and English words like 'helper' or 'long-term' in Latin script, no bullets or symbols): "
        f"{json.dumps({'title': title, 'pay': pay_str_en, 'job_length': job_length, 'training_given': training_given, 'pay_cycle': pay_cycle, 'job_code': code}, ensure_ascii=False)}"
    )
    try:
        out = _llm_generate(prompt, json_mode=False, timeout=5.0)
        return out.replace("*", "").replace("#", "").strip() or fallback
    except Exception as exc:
        log.warning("NLU job pitch fallback: %s", exc)
        return fallback


def rank_jobs_for_worker(
    jobs: list[dict[str, Any]],
    worker_profile: dict[str, Any],
    lang: str = "hi-IN",
) -> list[dict[str, Any]]:
    """Rank jobs by worker fit using Groq and attach a 1-sentence personalized pitch."""
    if not jobs:
        return []
    if len(jobs) == 1:
        j = dict(jobs[0])
        title = str(j.get("title") or "Helper")
        monthly = j.get("monthly_salary")
        pay_str = (
            f"{monthly} रुपये महीना"
            if j.get("pay_unit") == "month" and monthly
            else f"{int(j.get('daily_wage') or 0)} रुपये रोज़"
        ) if lang == "hi-IN" else (
            f"{monthly} rupees a month"
            if j.get("pay_unit") == "month" and monthly
            else f"{int(j.get('daily_wage') or 0)} rupees a day"
        )
        dist = j.get("distance_km")
        dist_str = (f", {dist} km दूर" if lang == "hi-IN" else f", {dist} km away") if dist is not None else ""
        j["ai_pitch"] = (
            f"आपके लिए {title} का काम है, {pay_str}{dist_str}।"
            if lang == "hi-IN"
            else f"We found {title}, {pay_str}{dist_str}."
        )
        return [j]
    compact_jobs = [
        {
            "job_code": str(j.get("job_code") or ""),
            "title": str(j.get("title") or "Helper"),
            "category": str(j.get("category") or ""),
            "pay": (
                f"Rs {j.get('monthly_salary')}/month"
                if j.get("pay_unit") == "month" and j.get("monthly_salary")
                else f"Rs {int(j.get('daily_wage') or 0)}/day"
            ),
            "daily_wage": int(j.get("daily_wage") or 0),
            "job_length": str(j.get("job_length") or "short"),
            "training_given": bool(j.get("training_given")),
            "distance_km": j.get("distance_km"),
            "hours_per_day": float(j.get("hours_per_day") or 8),
            "days_per_week": int(j.get("days_per_week") or 6),
        }
        for j in jobs[:6]
    ]
    prompt = (
        f"Speak in {lang} as a concise Indian job helpline executive. "
        f"Worker: {json.dumps(worker_profile, ensure_ascii=False)}. "
        f"Jobs: {json.dumps(compact_jobs, ensure_ascii=False)}. "
        "Rank the jobs best-to-worst fit (closest distance_km within max_km, wage, category). "
        'Return JSON: {"ranked": [{"job_code": "...", "pitch": "ONE short spoken sentence (under 18 words) with role, pay as offered (per month or per day), long-term/seasonal & training if true, and distance_km if present; Hindi in Devanagari + English loanwords in Latin, no symbols"}]}.'
    )
    try:
        raw = _llm_generate(prompt, json_mode=True, timeout=6.0)
        data = json.loads(raw)
        ranked = data.get("ranked") if isinstance(data, dict) else None
        if isinstance(ranked, list) and ranked:
            by_code = {str(j.get("job_code") or ""): dict(j) for j in jobs}
            out: list[dict[str, Any]] = []
            seen: set[str] = set()
            for item in ranked:
                if not isinstance(item, dict):
                    continue
                code = str(item.get("job_code") or "")
                if code in by_code and code not in seen:
                    seen.add(code)
                    row = by_code[code]
                    pitch = str(item.get("pitch") or "").replace("*", "").replace("#", "").strip()
                    if pitch:
                        row["ai_pitch"] = pitch
                    out.append(row)
            for j in jobs:
                code = str(j.get("job_code") or "")
                if code not in seen:
                    out.append(dict(j))
            if out:
                return out
    except Exception as exc:
        log.warning("NLU rank_jobs_for_worker fallback: %s", exc)
    return [dict(j) for j in jobs]


def extract_work_preferences(text: str, lang: str = "hi-IN") -> dict[str, Any]:
    """Extract categories, wage, daily_hours, weekly_days from one spoken sentence."""
    cleaned = (text or "").strip()
    if not cleaned:
        return {}
    prompt = (
        "This text came from speech-to-text (STT) and may have phonetic mishearings. "
        "Infer the closest work category and job preferences as JSON with keys: "
        f"categories (array from {sorted(VALID_CATEGORIES)}), "
        "min_daily_wage (integer rupees/day or null), "
        "daily_hours (integer 1-12 or null), "
        "weekly_days (integer 1-7 or null), "
        "wants_to_learn (boolean: true if worker says they have no skill yet and want to learn/fresher), "
        "needs_guidance (boolean: true if worker asks what jobs they can do, mentions only education like '10th pass', or is unsure what to pick), "
        "education (one of '8th', '10th', '12th', 'iti_diploma', 'graduate', or null), "
        "suggested_groups (array of integers 1-8 from [1:Construction, 2:Farming, 3:Driving/Delivery, 4:Repair/ITI, 5:Factory, 6:Shop/Office, 7:Beauty/Tailoring/Home, 8:Hotel/Health/Security] when needs_guidance is true), "
        f"summary (very short 1-sentence confirmation in {lang}). "
        "IMPORTANT: If the worker is asking what jobs they can do or only stating education (e.g. '10th pass hu kya kar sakta hu'), set categories to [] and needs_guidance to true. Never guess 'other' unless they name a specific job. Note: 'computer operator' maps ONLY to ['shop'], not 'factory'."
        f" Utterance: {cleaned!r}"
    )
    try:
        raw = _llm_generate(prompt, json_mode=True, timeout=6.0)
        data = json.loads(raw)
        if not isinstance(data, dict):
            data = {}
    except Exception as exc:
        log.warning("NLU work preferences fallback: %s", exc)
        data = {}

    if not data:
        low = cleaned.lower()
        kw_map = {
            "farm": ["farm", "kheti", "खेती", "harvest", "dairy", "poultry", "tractor", "डेयरी", "मुर्गी", "ट्रैक्टर", "खेत"],
            "construction": ["construction", "mason", "mistri", "painter", "carpenter", "welder", "tile", "निर्माण", "मिस्त्री", "पेंटर", "बढ़ई", "वेल्डर", "टाइल"],
            "factory": ["factory", "packing", "warehouse", "machine operator", "fitter", "quality", "फैक्ट्री", "फ़ैक्टरी", "पैकिंग", "गोदाम", "मशीन ऑपरेटर", "फ़िटर"],
            "shop": ["shop", "store", "dukaan", "cashier", "computer", "telecaller", "sales", "bank", "दुकान", "कैशियर", "कंप्यूटर", "टेलीकॉलर", "सेल्स"],
            "delivery": ["delivery", "courier", "loader", "loading", "डिलीवरी", "लोडिंग"],
            "driving": ["driving", "driver", "truck", "rickshaw", "ड्राइवर", "ड्राइविंग", "ट्रक", "रिक्शा"],
            "electrical": ["electric", "solar", "mobile", "ac", "bijli", "बिजली", "सोलर", "मोबाइल"],
            "plumbing": ["plumb", "pump", "mechanic", "प्लंब", "पंप", "मैकेनिक", "नल"],
            "tailoring": ["tailor", "silai", "beauty", "parlour", "सिलाई", "ब्यूटी", "पार्लर"],
            "domestic": ["domestic", "home", "house", "cook", "clean", "care", "घरेलू", "रसोइया", "सफ़ाई", "सफाई"],
            "other": ["hotel", "waiter", "ward", "nursing", "pharmacy", "security", "guard", "होटल", "वेटर", "वार्ड", "सुरक्षा", "गार्ड"],
        }
        cats = [cat for cat, kws in kw_map.items() if any(k in low for k in kws)]
        data = {"categories": cats}
        if any(k in low for k in ("seekhna", "sikhna", "learn", "fresher", "koi kaam nahi", "नहीं आता", "सीखना")):
            data["wants_to_learn"] = True
        guidance_kws = (
            "kya kar sakta", "kya kaam", "batao", "btayo", "samajh nahi", "suggest",
            "what can i do", "which job", "क्या कर सकता", "क्या काम", "बताइए", "समझ नहीं",
            "10th", "12th", "8th", "pass", "graduate", "iti", "diploma", "पढ़ा", "पास",
        )
        if not cats and any(k in low for k in guidance_kws):
            data["needs_guidance"] = True
            if "10th" in low or "12th" in low or "graduate" in low:
                data["suggested_groups"] = [6, 5, 3, 8]
            elif "iti" in low or "diploma" in low:
                data["suggested_groups"] = [4, 5, 6]
            else:
                data["suggested_groups"] = [5, 6, 3, 8]

    result: dict[str, Any] = {}
    if isinstance(data.get("categories"), list):
        cats = [c for c in data["categories"] if isinstance(c, str) and c in VALID_CATEGORIES]
        if cats:
            result["categories"] = list(dict.fromkeys(cats))
    wage = data.get("min_daily_wage")
    if isinstance(wage, (int, float)) and int(wage) > 0:
        result["min_daily_wage"] = int(wage)
    hours = data.get("daily_hours")
    if isinstance(hours, (int, float)) and 1 <= int(hours) <= 12:
        result["daily_hours"] = int(hours)
    days = data.get("weekly_days")
    if isinstance(days, (int, float)) and 1 <= int(days) <= 7:
        result["weekly_days"] = int(days)
    if isinstance(data.get("summary"), str) and data["summary"].strip():
        result["summary"] = data["summary"].strip().replace("*", "").replace("#", "")
    if isinstance(data.get("wants_to_learn"), bool):
        result["wants_to_learn"] = data["wants_to_learn"]
    if isinstance(data.get("needs_guidance"), bool):
        result["needs_guidance"] = data["needs_guidance"]
    if isinstance(data.get("education"), str) and data["education"] in {"8th", "10th", "12th", "iti_diploma", "graduate"}:
        result["education"] = data["education"]
    if isinstance(data.get("suggested_groups"), list):
        sg = [str(int(x)) for x in data["suggested_groups"] if isinstance(x, (int, float)) or (isinstance(x, str) and x.isdigit())]
        sg = [g for g in sg if g in {"1", "2", "3", "4", "5", "6", "7", "8"}]
        if sg:
            result["suggested_groups"] = list(dict.fromkeys(sg))[:4]
    return result


def classify_complaint(text: str, lang: str = "hi-IN") -> dict[str, str]:
    """Classify a spoken worker complaint into outcome + summary + polite reply."""
    cleaned = (text or "").strip()
    fallback_reply = (
        "आपकी समस्या दर्ज कर ली गई है। मदद के लिए आप 14434 या समाधान पोर्टल पर भी संपर्क कर सकते हैं।"
        if lang == "hi-IN"
        else "Your complaint has been recorded. For free help, call e-Shram 14434 or visit samadhan.labour.gov.in."
    )
    if not cleaned:
        return {"outcome": "other", "summary": "Reported via IVR", "reply": fallback_reply}
    prompt = (
        "Classify this worker complaint as JSON with keys: "
        'outcome (one of "paid_less", "not_paid", "unsafe", "other"), '
        "summary (short 1-line English summary), "
        f"reply (ONE polite, empathetic spoken sentence in {lang}, Hindi in Devanagari + English loanwords in Latin). "
        f"Complaint: {cleaned!r}"
    )
    try:
        raw = _llm_generate(prompt, json_mode=True, timeout=6.0)
        data = json.loads(raw)
        if isinstance(data, dict):
            outcome = str(data.get("outcome") or "other")
            if outcome not in {"paid_less", "not_paid", "unsafe", "other"}:
                outcome = "other"
            summary = str(data.get("summary") or cleaned)[:200]
            reply = str(data.get("reply") or fallback_reply).replace("*", "").replace("#", "").strip()
            return {"outcome": outcome, "summary": summary, "reply": reply or fallback_reply}
    except Exception as exc:
        log.warning("NLU complaint classification fallback: %s", exc)
    return {"outcome": "other", "summary": cleaned[:200], "reply": fallback_reply}


def extract_distance_km(text: str, lang: str = "hi-IN") -> int | None:
    """Extract travel distance in kilometres (integer >= 1) from spoken text."""
    import re

    cleaned = (text or "").strip()
    if not cleaned:
        return None
    m = re.search(r"\d+", cleaned)
    if m:
        val = int(m.group(0))
        if val > 0:
            return min(200, val)
    prompt = (
        f"This text came from speech-to-text (STT) in {lang} and may have phonetic mishearings: {cleaned!r}. "
        "Infer the maximum travel distance in kilometres as an integer. "
        'Return JSON: {"km": <integer or null>}. '
        "If they say 'nearby', 'paas', or 'walking', return 5."
    )
    try:
        raw = _llm_generate(prompt, json_mode=True, timeout=4.5)
        data = json.loads(raw)
        if isinstance(data, dict) and isinstance(data.get("km"), (int, float)) and int(data["km"]) > 0:
            return min(200, int(data["km"]))
    except Exception as exc:
        log.warning("NLU distance extraction fallback: %s", exc)
    return None


def extract_daily_hours(text: str, lang: str = "hi-IN") -> int | None:
    """Extract daily working hours (integer 1..12) from spoken text."""
    import re

    cleaned = (text or "").strip()
    if not cleaned:
        return None
    m = re.search(r"\d+", cleaned)
    if m:
        val = int(m.group(0))
        if 1 <= val <= 12:
            return val
    prompt = (
        f"This text came from speech-to-text (STT) in {lang} and may have phonetic mishearings: {cleaned!r}. "
        "Infer how many hours per day the worker can work (integer between 1 and 12). "
        'Return JSON: {"hours": <integer 1-12 or null>}. '
        "For example, 'aath ghante' -> 8, 'das' -> 10, 'full day' -> 8."
    )
    try:
        raw = _llm_generate(prompt, json_mode=True, timeout=4.5)
        data = json.loads(raw)
        if isinstance(data, dict) and isinstance(data.get("hours"), (int, float)):
            val = int(data["hours"])
            if 1 <= val <= 12:
                return val
    except Exception as exc:
        log.warning("NLU daily hours extraction fallback: %s", exc)
    return None


def evaluate_schemes_for_worker(
    candidate_schemes: list[dict[str, Any]],
    worker_profile: dict[str, Any],
    lang: str = "hi-IN",
) -> list[dict[str, Any]]:
    """Evaluate scheme suitability and surface only non-obvious eligibility conditions via LLM."""
    if not candidate_schemes:
        return []

    compact = []
    for s in candidate_schemes[:6]:
        name_map = s.get("name") or {}
        sum_map = s.get("summary") or {}
        elig_map = s.get("eligibility") or {}
        where_map = s.get("where") or {}
        compact.append(
            {
                "id": s.get("id"),
                "name": name_map.get(lang) or name_map.get("hi-IN") or name_map.get("en-IN") or "",
                "summary": sum_map.get(lang) or sum_map.get("hi-IN") or sum_map.get("en-IN") or "",
                "eligibility": elig_map.get(lang) or elig_map.get("hi-IN") or elig_map.get("en-IN") or "",
                "where": where_map.get(lang) or where_map.get("hi-IN") or where_map.get("en-IN") or "",
            }
        )

    prompt = (
        f"You are a Kaam Line welfare advisor speaking in {lang} (respectful 'आप', native script for Hindi/regional words, Latin script for English terms). "
        f"Worker profile: {json.dumps(worker_profile, ensure_ascii=False)}. "
        f"Candidate government schemes: {json.dumps(compact, ensure_ascii=False)}.\n"
        "For each scheme:\n"
        "1. Decide fit: 'likely' (profile already meets core criteria), 'check_condition' (depends on unknown special condition like land ownership, BPL card, women-only, 10th pass, age bracket, rural vs urban, etc.), or 'unlikely' (clearly contradicts profile).\n"
        "2. Write 'condition_note': ONLY mention non-obvious / special eligibility criteria that CANNOT be inferred from the worker's profile (for example: 'only if farmland is in your family name — landless farm workers do not qualify', or 'only for age 18-40').\n"
        "3. STRICTLY DO NOT mention basic universal documents/items people normally have (NEVER mention Aadhaar card, bank account, mobile number, passport photo, OTP).\n"
        "4. Write 'pitch': ONE very short spoken sentence (under 20 words, NO URLs, NO Cyber Cafe address) giving ONLY the scheme name and 2-3 key points (main benefit + key special condition if any). Full details go in SMS.\n"
        'Return STRICT JSON: {"schemes": [{"id": "...", "fit": "likely"|"check_condition"|"unlikely", "condition_note": "...", "pitch": "..."}]}'
    )

    by_id = {str(s.get("id")): dict(s) for s in candidate_schemes}
    try:
        raw = _llm_generate(prompt, json_mode=True, timeout=10.0)
        data = json.loads(raw)
        rows = data.get("schemes") if isinstance(data, dict) else None
        if isinstance(rows, list) and rows:
            out: list[dict[str, Any]] = []
            seen: set[str] = set()
            for r in rows:
                if not isinstance(r, dict):
                    continue
                sid = str(r.get("id") or "")
                fit = str(r.get("fit") or "check_condition")
                if sid not in by_id or sid in seen or fit == "unlikely":
                    continue
                seen.add(sid)
                item = by_id[sid]
                cond = str(r.get("condition_note") or "").replace("*", "").replace("#", "").strip()
                pitch = str(r.get("pitch") or "").replace("*", "").replace("#", "").strip()
                item["fit"] = fit
                item["condition_note"] = cond
                if pitch:
                    item["ai_pitch"] = pitch
                out.append(item)
            if out:
                return out
    except Exception as exc:
        log.warning("NLU scheme eligibility evaluation fallback: %s", exc)

    # Deterministic fallback using dataset's structured non-obvious eligibility text
    fallback_out: list[dict[str, Any]] = []
    for s in candidate_schemes[:6]:
        item = dict(s)
        elig_map = s.get("eligibility") or {}
        cond = str(elig_map.get(lang) or elig_map.get("hi-IN") or elig_map.get("en-IN") or "").strip()
        item["fit"] = "check_condition" if cond else "likely"
        item["condition_note"] = cond
        fallback_out.append(item)
    return fallback_out
