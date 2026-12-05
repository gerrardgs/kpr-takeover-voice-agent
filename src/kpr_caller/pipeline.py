"""Shared post-call processing used by the webhook, the fetch script and the simulator."""
from __future__ import annotations

from datetime import datetime, timezone

from .config import ROOT
from .contacts import append_dnc
from .extractor import extract
from .scoring import score_lead

DNC_PATH = ROOT / "data" / "dnc.csv"


def outcome_from(extracted: dict, score: dict) -> str:
    if extracted.get("opt_out"):
        return "opt_out"
    if score["tier"] == "NOT_ELIGIBLE":
        return "wrong_person" if extracted.get("reached_right_person") is False else "not_eligible"
    if extracted.get("interest_level") == "not_interested":
        return "declined"
    if extracted.get("consent_to_continue") is False:
        return "callback_requested" if extracted.get("preferred_callback_time") else "declined"
    return "completed"


def process_transcript(store, settings, call_id: str, contact_id: str | None, transcript: str, source: str,
                       phone: str | None = None, chat_json=None) -> dict:
    extracted = extract(transcript, chat_json=chat_json)
    score = score_lead(extracted, settings)
    now = datetime.now(timezone.utc)
    store.save_result(call_id, contact_id, source, transcript, extracted, score, now)
    outcome = outcome_from(extracted, score)
    store.set_outcome(call_id, outcome)
    if outcome == "opt_out" and phone:
        append_dnc(DNC_PATH, phone, "customer_opt_out_on_call", now.isoformat())
    return {"call_id": call_id, "outcome": outcome, "extracted": extracted, "score": score}
