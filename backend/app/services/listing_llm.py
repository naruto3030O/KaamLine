"""Sarvam LLM second opinion for the listing check.

Turned on only when SARVAM_API_KEY is set. The key stays on the server. Any failure (no key, timeout, HTTP error,
unexpected reply) returns None, and the listing check then uses its rules alone.
Docs: POST https://api.sarvam.ai/v1/chat/completions, header api-subscription-key, OpenAI-style body.
"""
import json
import logging
import re
from typing import Callable

import httpx

from app.core.config import settings

log = logging.getLogger(__name__)

SARVAM_CHAT_URL = "https://api.sarvam.ai/v1/chat/completions"
TIMEOUT_SECONDS = 20
MAX_TOKENS = 4096

SYSTEM = ("You are a strict safety reviewer for job listings shown to poor rural workers in India. "
          "Listings may be in any Indian language. Answer with one JSON object only.")


def extract_json_object(text: str | None) -> str | None:
    """Models sometimes wrap JSON in ``` fences or add a <think> block. Return just the first {...} object."""
    if not text:
        return None
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = re.search(r"\{.*\}", text, flags=re.S)
    return m.group(0) if m else None


def sarvam_second_opinion(prompt: str, *, client: httpx.Client | None = None) -> str | None:
    """Send the listing-check prompt to Sarvam. Returns the JSON text, or None if anything goes wrong."""
    key = settings.SARVAM_API_KEY.strip()
    if not key:
        return None
    # sarvam-105b reasons before it answers (about 800 to 1,500 tokens for one listing); 1,500 was too few.
    body = {"model": settings.SARVAM_LLM_MODEL, "temperature": 0, "max_tokens": MAX_TOKENS,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]}
    try:
        c = client or httpx.Client(timeout=TIMEOUT_SECONDS)
        try:
            r = c.post(SARVAM_CHAT_URL, json=body, headers={"api-subscription-key": key})
        finally:
            if client is None:
                c.close()
        if r.status_code != 200:
            log.warning("Sarvam second opinion: HTTP %s", r.status_code)   # never log the key or the body
            return None
        choice = r.json()["choices"][0]
        if choice.get("finish_reason") == "length":
            log.warning("Sarvam second opinion ran out of tokens before answering (max_tokens=%s)", MAX_TOKENS)
        content = choice["message"].get("content")
        out = extract_json_object(content)
        json.loads(out) if out else None          # make sure it is JSON before handing it on
        return out
    except Exception as e:  # timeout, network, bad JSON, unexpected shape
        log.warning("Sarvam second opinion failed: %s", type(e).__name__)
        return None


def llm_provider() -> Callable[[str], str | None] | None:
    """The second-opinion function to use, or None for rules only."""
    return sarvam_second_opinion if settings.SARVAM_API_KEY.strip() else None
