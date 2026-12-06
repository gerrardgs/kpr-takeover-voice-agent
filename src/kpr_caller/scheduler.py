"""Daily batch planner: picks up to `daily_call_cap` eligible contacts."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from .compliance import ComplianceGuard, Contact


@dataclass
class DailyPlan:
    selected: list[Contact] = field(default_factory=list)
    skipped: Counter = field(default_factory=Counter)
    already_today: int = 0

    def summary(self) -> dict:
        out = {"selected": len(self.selected), "skipped": dict(self.skipped)}
        if self.already_today:
            out["already_called_today"] = self.already_today
        return out


def start_of_campaign_day(guard: ComplianceGuard, now_utc: datetime) -> datetime:
    """Midnight of today's date in the campaign's home timezone (WIB), as UTC."""
    tz = ZoneInfo(guard.tz_map["WIB"])
    local_midnight = datetime.combine(now_utc.astimezone(tz).date(), time(0), tz)
    return local_midnight.astimezone(timezone.utc)


def plan_daily_batch(contacts: list[Contact], store, guard: ComplianceGuard, now_utc: datetime, cap: int) -> DailyPlan:
    """Eligible contacts first by fewest past attempts, then oldest consent.

    The cap is per calendar day (WIB), not per run: real calls already placed today
    are subtracted, so running the planner twice in one day never exceeds the cap.
    """
    plan = DailyPlan()
    plan.already_today = store.live_attempts_since(start_of_campaign_day(guard, now_utc))
    remaining = max(0, cap - plan.already_today)
    candidates: list[tuple[int, str, Contact]] = []
    for c in contacts:
        attempts, outcomes = store.history(c.contact_id)
        decision = guard.check_contact(c, attempts, outcomes, now_utc)
        if decision.allowed:
            candidates.append((len(attempts), c.consent_at or "9999", c))
        else:
            plan.skipped[decision.reason] += 1
    candidates.sort(key=lambda t: (t[0], t[1]))
    for _, _, c in candidates[:remaining]:
        plan.selected.append(c)
    if len(candidates) > remaining:
        plan.skipped["over_daily_cap"] += len(candidates) - remaining
    return plan
