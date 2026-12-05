"""Turn a call transcript into structured, validated data."""
from __future__ import annotations

import json
from typing import Callable

from jsonschema import Draft202012Validator

from .config import read_text

SCHEMA = json.loads(read_text("agent/extraction_schema.json"))
VALIDATOR = Draft202012Validator(SCHEMA)

DEFAULTS = {
    "rate_type": "unknown",
    "interest_level": "unknown",
    "preferred_channel": "unknown",
    "opt_out": False,
    "wants_human": False,
    "suspected_scam_concern": False,
    "sensitive_data_mentioned": False,
    "summary_id": "",
}

EXTRACTION_PROMPT = """You extract data from a phone call transcript between an AI agent and an Indonesian customer about KPR take over (mortgage refinancing).
Return ONE JSON object that follows this JSON Schema exactly:
{schema}

Rules:
- Use only what the CUSTOMER (User) said. Do not copy numbers the agent suggested.
- Use null when the customer did not say something. Never guess.
- Convert Indonesian amounts to rupiah numbers: "500 juta" = 500000000, "1,2 M" = 1200000000, "4 jutaan" = 4000000.
- If a range is given ("300 sampai 400 juta"), use the midpoint.
- interest_level: "interested" only for a clear yes ("boleh", "mau", "iya tertarik").
  Hedged answers ("mungkin", "lihat dulu", "kalau memang bisa", "nanti saya pikir") = "maybe".
- opt_out is true if the customer asks not to be contacted again in any wording.
- summary_id: two short sentences in Bahasa Indonesia.
"""


def normalize(data: dict) -> dict:
    """Fill defaults, drop unknown keys, coerce simple types."""
    out = {k: data.get(k, DEFAULTS.get(k)) for k in SCHEMA["properties"]}
    for k, v in DEFAULTS.items():
        if out.get(k) is None:
            out[k] = v
    for k in ("kpr_age_years", "remaining_tenor_years", "outstanding_principal_idr", "current_rate_pct", "monthly_installment_idr"):
        v = out.get(k)
        if isinstance(v, str):
            try:
                out[k] = float(v.replace(",", "."))
            except ValueError:
                out[k] = None
    return out


def validate(data: dict) -> list[str]:
    return [e.message for e in VALIDATOR.iter_errors(data)]


def extract(transcript: str, chat_json: Callable[[list[dict]], dict] | None = None, retries: int = 1) -> dict:
    if chat_json is None:
        from .llm import chat_json as default_chat_json

        chat_json = default_chat_json
    messages = [
        {"role": "system", "content": EXTRACTION_PROMPT.format(schema=json.dumps(SCHEMA, ensure_ascii=False))},
        {"role": "user", "content": f"TRANSCRIPT:\n{transcript}"},
    ]
    last_errors: list[str] = []
    for _ in range(retries + 1):
        data = normalize(chat_json(messages))
        last_errors = validate(data)
        if not last_errors:
            return data
        messages.append({"role": "assistant", "content": json.dumps(data, ensure_ascii=False)})
        messages.append({"role": "user", "content": "Fix these schema errors and return the full JSON again: " + "; ".join(last_errors)})
    raise ValueError(f"Extraction failed validation: {last_errors}")


def from_retell_call(call: dict, chat_json=None) -> tuple[str, dict]:
    """Prefer our own extraction from the transcript; Retell's analysis is kept as extra context."""
    transcript = call.get("transcript") or ""
    data = extract(transcript, chat_json=chat_json) if transcript else normalize({})
    analysis = call.get("call_analysis") or {}
    if analysis.get("call_summary") and not data.get("summary_id"):
        data["summary_id"] = analysis["call_summary"]
    return transcript, data
