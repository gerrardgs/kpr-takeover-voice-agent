"""Daily batch planner: picks up to `daily_call_cap` eligible contacts."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from .compliance import ComplianceGuard, Contact


@dataclass
class DailyPlan:
    selected: list[Contact] = field(default_factory=list)
    skipped: Counter = field(default_factory=Counter)

    def summary(self) -> dict:
        return {"selected": len(self.selected), "skipped": dict(self.skipped)}


def plan_daily_batch(contacts: list[Contact], store, guard: ComplianceGuard, now_utc: datetime, cap: int) -> DailyPlan:
    """Eligible contacts first by fewest past attempts, then oldest consent."""
    plan = DailyPlan()
    candidates: list[tuple[int, str, Contact]] = []
    for c in contacts:
        attempts, outcomes = store.history(c.contact_id)
        decision = guard.check_contact(c, attempts, outcomes, now_utc)
        if decision.allowed:
            candidates.append((len(attempts), c.consent_at or "9999", c))
        else:
            plan.skipped[decision.reason] += 1
    candidates.sort(key=lambda t: (t[0], t[1]))
    for _, _, c in candidates[:cap]:
        plan.selected.append(c)
    if len(candidates) > cap:
        plan.skipped["over_daily_cap"] += len(candidates) - cap
    return plan
