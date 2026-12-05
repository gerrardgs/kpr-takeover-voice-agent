"""Savings estimate and lead scoring.

The estimate is deliberately conservative and transparent: it is a triage signal
for a human KPR specialist, never a number the voice agent says to the customer.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict


def monthly_payment(principal: float, annual_rate_pct: float, years: float) -> float:
    """Standard annuity formula. Returns 0 for invalid inputs."""
    n = round(years * 12)
    if principal <= 0 or n <= 0:
        return 0.0
    r = annual_rate_pct / 100 / 12
    if r == 0:
        return principal / n
    return principal * r / (1 - (1 + r) ** -n)


@dataclass
class SavingsEstimate:
    current_monthly: float
    new_monthly: float
    monthly_saving: float
    gross_saving_total: float
    switching_costs: float
    net_saving_total: float
    breakeven_months: int | None

    def to_dict(self) -> dict:
        return {k: (round(v) if isinstance(v, float) else v) for k, v in asdict(self).items()}


def estimate_savings(principal: float, current_rate_pct: float, remaining_years: float, assumptions: dict) -> SavingsEstimate:
    new_rate = float(assumptions["candidate_new_rate_pct"])
    cur = monthly_payment(principal, current_rate_pct, remaining_years)
    new = monthly_payment(principal, new_rate, remaining_years)
    n = round(remaining_years * 12)
    monthly_saving = cur - new
    gross = monthly_saving * n
    costs = (
        principal * float(assumptions["early_repayment_penalty_pct"]) / 100
        + principal * float(assumptions["provision_fee_pct"]) / 100
        + float(assumptions["fixed_costs_idr"])
    )
    breakeven = math.ceil(costs / monthly_saving) if monthly_saving > 0 else None
    return SavingsEstimate(cur, new, monthly_saving, gross, costs, gross - costs, breakeven)


def score_lead(result: dict, settings) -> dict:
    """Return tier (HOT / WARM / COLD / DO_NOT_CALL / NOT_ELIGIBLE) with reasons."""
    reasons: list[str] = []
    if result.get("opt_out"):
        return {"tier": "DO_NOT_CALL", "reasons": ["customer opted out"], "savings": None}
    if result.get("reached_right_person") is False:
        return {"tier": "NOT_ELIGIBLE", "reasons": ["wrong person answered"], "savings": None}
    if result.get("has_active_kpr") is False:
        return {"tier": "NOT_ELIGIBLE", "reasons": ["no active KPR"], "savings": None}

    savings = None
    p, rate, yrs = result.get("outstanding_principal_idr"), result.get("current_rate_pct"), result.get("remaining_tenor_years")
    if p and rate and yrs:
        savings = estimate_savings(float(p), float(rate), float(yrs), settings["takeover_assumptions"])
        reasons.append(f"estimated net saving Rp{savings.net_saving_total:,.0f}")
    else:
        reasons.append("not enough numbers for a savings estimate")

    interest = result.get("interest_level", "unknown")
    floating = result.get("rate_type") == "floating"
    if floating:
        reasons.append("rate already floating")
    hot_floor = float(settings["scoring"]["hot_min_net_savings_idr"])

    if interest == "interested" and (savings is None or savings.net_saving_total >= hot_floor):
        tier = "HOT"
    elif interest in ("interested", "maybe") or (floating and interest != "not_interested"):
        tier = "WARM"
    else:
        tier = "COLD"
    if savings is not None and savings.net_saving_total <= 0 and tier == "HOT":
        tier = "WARM"
        reasons.append("switching costs may exceed savings, specialist must check")
    if result.get("wants_human"):
        reasons.append("asked for a human specialist")
    return {"tier": tier, "reasons": reasons, "savings": savings.to_dict() if savings else None}
