"""Compliance guard. Every dial goes through `check_contact` and `check_time` first.

Rules encoded (prototype interpretation, not legal advice):
- Only contacts with recorded opt-in consent are eligible.
- Do-not-call list and opt-outs are honoured permanently.
- Calls only Monday to Saturday, 08:00 to 18:00 in the CONTACT's local time,
  never on Indonesian national holidays or configured extra blocked dates.
- Attempt limits and spacing between attempts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import holidays

E164_ID = re.compile(r"^\+62[0-9]{8,13}$")


@dataclass
class Contact:
    contact_id: str
    name: str
    phone: str
    timezone_code: str  # WIB / WITA / WIT
    consent: bool
    consent_source: str
    consent_at: str  # ISO date the consent was recorded


@dataclass
class Decision:
    allowed: bool
    reason: str


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"[^0-9+]", "", raw.strip())
    if digits.startswith("08"):
        digits = "+62" + digits[1:]
    elif digits.startswith("62"):
        digits = "+" + digits
    return digits


def mask_phone(phone: str) -> str:
    """Keep logs free of full phone numbers."""
    return phone[:5] + "*" * max(len(phone) - 8, 0) + phone[-3:] if len(phone) > 8 else "***"


class ComplianceGuard:
    def __init__(self, settings, dnc_numbers: set[str] | None = None):
        self.s = settings
        self.dnc = {normalize_phone(n) for n in (dnc_numbers or set())}
        win = settings["calling_window"]
        self.weekdays = set(win["weekdays"])
        self.start_hour = int(win["start_hour"])
        self.end_hour = int(win["end_hour"])
        self.skip_holidays = bool(win.get("skip_national_holidays", True))
        self.extra_blocked = {date.fromisoformat(d) for d in win.get("extra_blocked_dates", [])}
        self.tz_map = settings["timezones"]

    # ---- contact level -------------------------------------------------
    def check_contact(self, c: Contact, attempts: list[datetime], outcomes: list[str], now_utc: datetime) -> Decision:
        phone = normalize_phone(c.phone)
        if not c.consent:
            return Decision(False, "no_consent")
        if not E164_ID.match(phone):
            return Decision(False, "invalid_phone")
        if phone in self.dnc:
            return Decision(False, "do_not_call")
        stop = set(self.s["campaign"]["stop_after_outcomes"])
        hit = stop.intersection(outcomes)
        if hit:
            return Decision(False, f"closed:{sorted(hit)[0]}")
        if len(attempts) >= int(self.s["campaign"]["max_attempts_per_contact"]):
            return Decision(False, "max_attempts_reached")
        if attempts:
            gap = timedelta(hours=int(self.s["campaign"]["min_hours_between_attempts"]))
            if now_utc - max(attempts) < gap:
                return Decision(False, "too_soon_since_last_attempt")
        return self.check_time(c.timezone_code, now_utc)

    # ---- time level ----------------------------------------------------
    def local_now(self, tz_code: str, now_utc: datetime) -> datetime:
        tz_name = self.tz_map.get(tz_code)
        if not tz_name:
            raise ValueError(f"Unknown timezone code: {tz_code}")
        return now_utc.astimezone(ZoneInfo(tz_name))

    def is_blocked_day(self, d: date) -> bool:
        if d in self.extra_blocked:
            return True
        if self.skip_holidays and d in holidays.Indonesia(years=d.year):
            return True
        return False

    def check_time(self, tz_code: str, now_utc: datetime) -> Decision:
        try:
            local = self.local_now(tz_code, now_utc)
        except ValueError:
            return Decision(False, "unknown_timezone")
        if local.weekday() not in self.weekdays:
            return Decision(False, "outside_days")
        if self.is_blocked_day(local.date()):
            return Decision(False, "national_holiday_or_blocked_date")
        if not (self.start_hour <= local.hour < self.end_hour):
            return Decision(False, "outside_hours")
        return Decision(True, "ok")
