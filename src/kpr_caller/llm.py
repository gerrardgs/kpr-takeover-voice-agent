"""Provider-agnostic chat helper using the OpenAI Python SDK.

Works with OpenAI directly, or with any OpenAI-compatible endpoint by setting
LLM_BASE_URL (for example Google Gemini's OpenAI-compatible endpoint
https://generativelanguage.googleapis.com/v1beta/openai/).
"""
from __future__ import annotations

import json
import os
import re
import time

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError

_LAST_CALL_TS = 0.0


def _client() -> OpenAI:
    key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("Set LLM_API_KEY (or OPENAI_API_KEY) in .env")
    base = os.getenv("LLM_BASE_URL") or None
    return OpenAI(api_key=key, base_url=base, timeout=60.0, max_retries=0)


def model_name() -> str:
    return os.getenv("LLM_MODEL", "gpt-4o-mini")


def _retry_delay(err: Exception, attempt: int) -> float | None:
    msg = str(err)
    if "PerDay" in msg or "per day" in msg.lower():
        return None
    m = re.search(r"retry in (\d+(?:\.\d+)?)s", msg, re.IGNORECASE)
    if m:
        return min(70.0, float(m.group(1)) + 1.5)
    if isinstance(err, RateLimitError):
        return min(65.0, 20.0 * (attempt + 1))
    return min(30.0, 5.0 * (attempt + 1))


def chat(messages: list[dict], temperature: float = 0.4, json_mode: bool = False) -> str:
    global _LAST_CALL_TS
    min_interval = float(os.getenv("LLM_MIN_INTERVAL_SEC", "0") or 0)
    kwargs = {"model": model_name(), "messages": messages, "temperature": temperature}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    for attempt in range(6):
        if min_interval > 0:
            wait = min_interval - (time.monotonic() - _LAST_CALL_TS)
            if wait > 0:
                time.sleep(wait)
        try:
            _LAST_CALL_TS = time.monotonic()
            resp = _client().chat.completions.create(**kwargs)
            return resp.choices[0].message.content or ""
        except (RateLimitError, APITimeoutError, APIConnectionError) as err:
            delay = _retry_delay(err, attempt) if attempt < 5 else None
            if delay is None:
                raise
            time.sleep(delay)
        except APIStatusError as err:
            if err.status_code < 500 or attempt >= 5:
                raise
            time.sleep(min(30.0, 5.0 * (attempt + 1)))
    raise RuntimeError("LLM call exhausted retries")


def chat_json(messages: list[dict], temperature: float = 0.0) -> dict:
    raw = chat(messages, temperature=temperature, json_mode=True)
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        raw = raw[raw.find("{"):]
    return json.loads(raw)
