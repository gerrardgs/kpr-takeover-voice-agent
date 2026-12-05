"""Pull finished Retell calls (for example web calls you made from the dashboard),
then extract, score and report them. Use this when you have no public webhook URL.

Usage:
  python scripts/fetch_calls.py                 # latest 20 calls of RETELL_AGENT_ID
  python scripts/fetch_calls.py call_abc123     # specific call ids
"""
import json
import os
import sys

import _bootstrap  # noqa: F401
from datetime import datetime, timezone

from kpr_caller.config import ROOT, load_settings
from kpr_caller.pipeline import process_transcript
from kpr_caller.report import write_reports
from kpr_caller.retell_client import RetellClient
from kpr_caller.storage import Store


def main() -> None:
    settings = load_settings()
    client = RetellClient(settings)
    store = Store(ROOT / "outputs" / "calls.db")
    ids = sys.argv[1:] or [c["call_id"] for c in client.list_calls(limit=20, agent_id=os.getenv("RETELL_AGENT_ID"))]
    out_dir = ROOT / "outputs" / "retell_calls"
    out_dir.mkdir(parents=True, exist_ok=True)
    for call_id in ids:
        call = client.get_call(call_id)
        transcript = call.get("transcript") or ""
        if not transcript:
            print(f"{call_id}: no transcript yet (status {call.get('call_status')})")
            continue
        store.add_attempt(call_id, call.get("metadata", {}).get("contact_id", "web_call_demo"), "web_call",
                          datetime.now(timezone.utc), True, call.get("call_type", "web_call"))
        result = process_transcript(store, settings, call_id, None, transcript, "retell_fetch")
        record = {"call_id": call_id, "call_type": call.get("call_type"), "duration_ms": call.get("duration_ms"),
                  "recording_url": call.get("recording_url"), "public_log_url": call.get("public_log_url"),
                  "retell_call_analysis": call.get("call_analysis"), "transcript": transcript, **result}
        (out_dir / f"{call_id}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{call_id}: outcome={result['outcome']} tier={result['score']['tier']}")
    # Web-call reports go next to the call files, so the simulation report in outputs/ stays as it is.
    write_reports([r for r in store.all_results() if r["source"] == "retell_fetch"], out_dir)


if __name__ == "__main__":
    main()
