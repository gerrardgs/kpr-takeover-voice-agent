"""Load the contact list and do-not-call list from CSV files."""
from __future__ import annotations

import csv
from pathlib import Path

from .compliance import Contact, normalize_phone

TRUE_VALUES = {"1", "true", "yes", "y", "ya"}


def load_contacts(path: str | Path) -> list[Contact]:
    with open(path, encoding="utf-8", newline="") as fh:
        return [
            Contact(
                contact_id=row["contact_id"].strip(),
                name=row["name"].strip(),
                phone=normalize_phone(row["phone"]),
                timezone_code=row.get("timezone", "WIB").strip().upper(),
                consent=row.get("consent", "").strip().lower() in TRUE_VALUES,
                consent_source=row.get("consent_source", "").strip(),
                consent_at=row.get("consent_at", "").strip(),
            )
            for row in csv.DictReader(fh)
        ]


def load_dnc(path: str | Path) -> set[str]:
    p = Path(path)
    if not p.exists():
        return set()
    with open(p, encoding="utf-8", newline="") as fh:
        return {normalize_phone(r["phone"]) for r in csv.DictReader(fh) if r.get("phone")}


def append_dnc(path: str | Path, phone: str, reason: str, at_iso: str) -> None:
    p = Path(path)
    new_file = not p.exists()
    with open(p, "a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        if new_file:
            w.writerow(["phone", "reason", "added_at"])
        w.writerow([normalize_phone(phone), reason, at_iso])
