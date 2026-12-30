"""The only module that knows which LLM is used."""
import json
import logging
import time
import httpx
from app.core.config import get_settings


log = logging.getLogger(__name__)
ATTEMPTS = 3


class LLMError(Exception):
    """Message is safe to show the user."""


def generate_json(system: str, prompt: str, schema: dict) -> tuple[dict, dict]:
    s = get_settings()
    if s.llm_provider != "gemini" or not s.gemini_api_key:
        raise LLMError("The language model is not configured. Set GEMINI_API_KEY in .env")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{s.llm_model}:generateContent"
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema}}
    for attempt in range(1, ATTEMPTS + 1):
        try:  # the key goes in a header, never in the URL, which gets logged
            r = httpx.post(url, headers={"x-goog-api-key": s.gemini_api_key}, json=body,
                           timeout=httpx.Timeout(120, connect=30))
        except httpx.HTTPError as exc:
            log.warning("LLM request attempt %s failed: %s: %s", attempt, type(exc).__name__, exc)
            failure = f"Could not reach the language model ({type(exc).__name__}). Try again"
        else:
            if r.status_code < 500:
                break
            log.warning("LLM attempt %s returned HTTP %s", attempt, r.status_code)
            failure = f"The language model is unavailable (HTTP {r.status_code}). Try again"
        if attempt == ATTEMPTS:
            raise LLMError(failure)
        time.sleep(2 * attempt)
    if r.status_code == 429:
        raise LLMError("Language model quota or rate limit reached. Try later")
    if r.status_code != 200:
        log.warning("LLM returned HTTP %s: %s", r.status_code, r.text[:500])
        raise LLMError(f"The language model returned HTTP {r.status_code}. Check LLM_MODEL and the API key")
    try:
        data = r.json()
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        usage = data.get("usageMetadata", {})
        return json.loads(text), {"input_tokens": usage.get("promptTokenCount"),
                                  "output_tokens": usage.get("candidatesTokenCount")}
    except (KeyError, IndexError, ValueError):
        raise LLMError("The language model returned an unusable response. Try again")
