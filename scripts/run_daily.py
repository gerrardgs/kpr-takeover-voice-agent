"""Plan today's batch (max 100) and dial through Retell.

Default is DRY RUN: nothing is dialed, the plan and the would-be requests are printed.
Live dialing needs dry_run: false in config/settings.yaml AND ALLOW_LIVE_CALLS=yes in .env,
plus your own telephony that can reach Indonesian numbers.

Usage:
  python scripts/run_daily.py --contacts data/contacts_sample.csv
  python scripts/run_daily.py --contacts data/contacts_sample.csv --now 2026-12-07T03:00:00Z
"""
import argparse
import json
from datetime import datetime, timezone

import _bootstrap  # noqa: F401
from kpr_caller.compliance import ComplianceGuard, mask_phone
from kpr_caller.config import ROOT, load_settings
from kpr_caller.contacts import load_contacts, load_dnc
from kpr_caller.retell_client import RetellClient
from kpr_caller.scheduler import plan_daily_batch
from kpr_caller.storage import Store


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--contacts", default=str(ROOT / "data" / "contacts_sample.csv"))
    ap.add_argument("--now", help="Simulated current time in ISO format (UTC), for testing the calling window")
    args = ap.parse_args()

    settings = load_settings()
    now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else datetime.now(timezone.utc)
    store = Store(ROOT / "outputs" / "calls.db")
    guard = ComplianceGuard(settings, load_dnc(ROOT / "data" / "dnc.csv"))
    contacts = load_contacts(args.contacts)
    cap = int(settings["campaign"]["daily_call_cap"])

    plan = plan_daily_batch(contacts, store, guard, now, cap)
    mode = "DRY RUN" if settings.dry_run else "LIVE"
    print(f"[{mode}] now={now.isoformat()} contacts={len(contacts)} plan={json.dumps(plan.summary())}")

    client = RetellClient(settings)
    placed = 0
    for c in plan.selected:
        if not settings.dry_run and c.consent_source.upper().startswith("SAMPLE"):
            print(f"  skip {c.contact_id}: sample data is never dialed live")
            continue
        # Re-check right before dialing: time may have moved past the window during the batch.
        attempts, outcomes = store.history(c.contact_id)
        decision = guard.check_contact(c, attempts, outcomes, datetime.now(timezone.utc) if not args.now else now)
        if not decision.allowed:
            print(f"  skip {c.contact_id}: {decision.reason}")
            continue
        resp = client.create_phone_call(
            to_number=c.phone,
            dynamic_vars={"customer_name": c.name, "company_name": settings["company_name"],
                          "consent_source": c.consent_source, "customer_timezone": c.timezone_code},
            metadata={"contact_id": c.contact_id, "campaign": "kpr_takeover_prototype"},
        )
        store.add_attempt(resp["call_id"], c.contact_id, mask_phone(c.phone), now, settings.dry_run, resp.get("call_status", "registered"))
        placed += 1
        if placed <= 3:
            print(f"  {c.contact_id} {mask_phone(c.phone)} -> {resp['call_id']} ({resp.get('call_status')})")
    print(f"[{mode}] calls placed: {placed}")


if __name__ == "__main__":
    main()
