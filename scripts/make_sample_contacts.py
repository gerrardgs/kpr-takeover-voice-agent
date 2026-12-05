"""Generate 130 FAKE contacts to demonstrate the 100/day cap and the compliance filters.
Numbers use the +62 800 range and consent_source starts with SAMPLE, which run_daily.py never dials live.
"""
import csv
import random

import _bootstrap  # noqa: F401
from kpr_caller.config import ROOT

random.seed(42)
FIRST = ["Budi", "Sari", "Andi", "Rina", "Hendra", "Dewi", "Agus", "Maya", "Rudi", "Lina", "Fajar", "Nina", "Yoga", "Tari", "Eko"]
LAST = ["Santoso", "Wulandari", "Pratama", "Kusuma", "Wijaya", "Lestari", "Saputra", "Hidayat", "Siregar", "Nugroho"]
TZ = ["WIB"] * 7 + ["WITA"] * 2 + ["WIT"]

rows = []
for i in range(1, 131):
    consent = i % 13 != 0           # some contacts without consent, to show the filter
    rows.append({
        "contact_id": f"C{i:04d}",
        "name": f"{random.choice(FIRST)} {random.choice(LAST)}",
        "phone": f"+62800{i:07d}",
        "timezone": random.choice(TZ),
        "consent": "yes" if consent else "no",
        "consent_source": "SAMPLE_FAKE_DATA_web_form" if consent else "",
        "consent_at": f"2026-11-{(i % 28) + 1:02d}",
    })

with open(ROOT / "data" / "contacts_sample.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

with open(ROOT / "data" / "dnc.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["phone", "reason", "added_at"])
    w.writerow(["+628000000007", "sample_opt_out", "2026-11-30T00:00:00+00:00"])
    w.writerow(["+628000000021", "sample_opt_out", "2026-11-30T00:00:00+00:00"])
print("wrote data/contacts_sample.csv and data/dnc.csv")
