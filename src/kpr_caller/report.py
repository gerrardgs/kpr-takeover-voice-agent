"""Build a lead CSV and a Markdown report from stored results."""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

TIER_ORDER = {"HOT": 0, "WARM": 1, "COLD": 2, "NOT_ELIGIBLE": 3, "DO_NOT_CALL": 4}


def write_reports(results: list[dict], out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    results = sorted(results, key=lambda r: TIER_ORDER.get(r["score"]["tier"], 9))

    csv_path = out / "leads.csv"
    with open(csv_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["call_id", "source", "tier", "bank", "rate_type", "rate_pct", "principal_idr",
                    "remaining_years", "est_net_saving_idr", "channel", "callback_time", "opt_out", "summary"])
        for r in results:
            e, s = r["extracted"], r["score"]
            w.writerow([r["call_id"], r["source"], s["tier"], e.get("bank_name"), e.get("rate_type"),
                        e.get("current_rate_pct"), e.get("outstanding_principal_idr"), e.get("remaining_tenor_years"),
                        (s.get("savings") or {}).get("net_saving_total"), e.get("preferred_channel"),
                        e.get("preferred_callback_time"), e.get("opt_out"), e.get("summary_id")])

    tiers = Counter(r["score"]["tier"] for r in results)
    md = ["# Call results report", "", f"Total processed calls: {len(results)}", ""]
    md += ["| Tier | Count |", "|---|---|"] + [f"| {t} | {tiers.get(t, 0)} |" for t in TIER_ORDER] + [""]
    for r in results:
        e, s = r["extracted"], r["score"]
        md += [f"## {r['call_id']} ({r['source']}): {s['tier']}", "",
               f"- Summary: {e.get('summary_id')}",
               f"- Reasons: {'; '.join(s['reasons'])}",
               f"- Opt-out: {e.get('opt_out')} | Wants human: {e.get('wants_human')} | Scam concern: {e.get('suspected_scam_concern')}",
               ""]
    md_path = out / "report.md"
    md_path.write_text("\n".join(md), encoding="utf-8")
    return csv_path, md_path
