"""Retell webhook receiver.

Run:  uvicorn kpr_caller.webhook:app --port 8000   (from the src/ folder, or with PYTHONPATH=src)
Expose it with a tunnel (for example ngrok) and paste the URL into the agent's webhook setting.

Retell sends JSON {"event": ..., "call": {...}} and signs it with the x-retell-signature header.
Retell retries if it gets no 2xx within 10 seconds, so we acknowledge first and process in the background.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone

from fastapi import BackgroundTasks, FastAPI, Request, Response
from fastapi.responses import JSONResponse

from .compliance import mask_phone
from .config import ROOT, load_settings
from .pipeline import process_transcript
from .storage import Store

log = logging.getLogger("kpr_webhook")
logging.basicConfig(level=logging.INFO)

settings = load_settings()
store = Store(ROOT / "outputs" / "calls.db")
app = FastAPI(title="KPR take over call webhook")


def signature_ok(raw_body: str, signature: str) -> bool:
    if os.getenv("SKIP_SIGNATURE_CHECK", "").lower() == "yes":  # local testing only
        return True
    api_key = os.getenv("RETELL_API_KEY", "")
    try:
        from retell import Retell
    except ImportError:
        log.error("retell-sdk not installed; refusing unsigned webhook")
        return False
    return bool(Retell(api_key=api_key).verify(raw_body, api_key=api_key, signature=signature))


def handle_analyzed(call: dict) -> None:
    call_id = call["call_id"]
    transcript = call.get("transcript") or ""
    if not transcript:
        store.set_outcome(call_id, "no_conversation")
        return
    contact_id = (call.get("metadata") or {}).get("contact_id") or store.contact_for_call(call_id)
    phone = call.get("to_number")
    try:
        result = process_transcript(store, settings, call_id, contact_id, transcript, "retell_webhook", phone=phone)
    except Exception:  # LLM or validation failure: keep a trace and allow a retry instead of losing the call
        log.exception("call %s: processing failed; event released for retry (or run scripts/fetch_calls.py %s)",
                      call_id, call_id)
        store.set_outcome(call_id, "processing_failed")
        store.forget_event("call_analyzed", call_id)
        return
    log.info("call %s to %s -> %s / %s", call_id, mask_phone(phone or ""), result["outcome"], result["score"]["tier"])


@app.post("/webhook")
async def webhook(request: Request, background: BackgroundTasks):
    raw = (await request.body()).decode("utf-8")
    if not signature_ok(raw, request.headers.get("x-retell-signature", "")):
        return JSONResponse(status_code=401, content={"message": "Unauthorized"})
    payload = json.loads(raw)
    event, call = payload.get("event"), payload.get("call", {})
    call_id = call.get("call_id", "unknown")
    if not store.first_time_event(event, call_id, datetime.now(timezone.utc)):
        return Response(status_code=204)  # duplicate delivery
    if event == "call_analyzed":
        background.add_task(handle_analyzed, call)
    elif event == "call_ended" and call.get("disconnection_reason"):
        log.info("call %s ended: %s", call_id, call["disconnection_reason"])
    return Response(status_code=204)


@app.get("/health")
def health():
    return {"ok": True, "dry_run": settings.dry_run}
