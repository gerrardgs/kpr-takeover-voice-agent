import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kpr_caller.compliance import ComplianceGuard, Contact, normalize_phone  # noqa: E402
from kpr_caller.config import load_settings  # noqa: E402
from kpr_caller.extractor import extract, normalize, validate  # noqa: E402
from kpr_caller.pipeline import outcome_from  # noqa: E402
from kpr_caller.scheduler import plan_daily_batch  # noqa: E402
from kpr_caller.scoring import estimate_savings, monthly_payment, score_lead  # noqa: E402
from kpr_caller.storage import Store  # noqa: E402

S = load_settings()


def contact(i=1, consent=True, tz="WIB", phone=None):
    return Contact(f"C{i}", "Test", phone or f"+62800{i:07d}", tz, consent, "SAMPLE", "2026-11-01")


def utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


# ---------- compliance ----------
def test_phone_normalization():
    assert normalize_phone("0812-3456-7890") == "+6281234567890"
    assert normalize_phone("62 812 3456 7890") == "+6281234567890"


def test_window_monday_morning_wib_allowed():
    g = ComplianceGuard(S)
    # Monday 7 Dec 2026, 10:00 WIB = 03:00 UTC
    assert g.check_time("WIB", utc("2026-12-07T03:00:00")).allowed


def test_sunday_blocked():
    g = ComplianceGuard(S)
    assert g.check_time("WIB", utc("2026-12-06T03:00:00")).reason == "outside_days"


def test_after_six_pm_local_blocked_but_other_zone_ok():
    g = ComplianceGuard(S)
    t = utc("2026-12-07T10:30:00")  # 17:30 WIB, 18:30 WITA, 19:30 WIT
    assert g.check_time("WIB", t).allowed
    assert g.check_time("WITA", t).reason == "outside_hours"
    assert g.check_time("WIT", t).reason == "outside_hours"


def test_before_eight_am_blocked():
    g = ComplianceGuard(S)
    assert g.check_time("WIB", utc("2026-12-07T00:30:00")).reason == "outside_hours"  # 07:30 WIB


def test_christmas_holiday_blocked():
    g = ComplianceGuard(S)
    # 25 Dec 2026 is a Friday and a national holiday
    assert g.check_time("WIB", utc("2026-12-25T03:00:00")).reason == "national_holiday_or_blocked_date"


def test_consent_dnc_and_attempt_rules():
    now = utc("2026-12-07T03:00:00")
    g = ComplianceGuard(S, dnc_numbers={"+628000000002"})
    assert g.check_contact(contact(1, consent=False), [], [], now).reason == "no_consent"
    assert g.check_contact(contact(2), [], [], now).reason == "do_not_call"
    assert g.check_contact(contact(3, phone="12345"), [], [], now).reason == "invalid_phone"
    assert g.check_contact(contact(4), [now], [], now).reason == "too_soon_since_last_attempt"
    old = [utc("2026-11-01T03:00:00")] * 3
    assert g.check_contact(contact(5), old, [], now).reason == "max_attempts_reached"
    assert g.check_contact(contact(6), [], ["opt_out"], now).reason.startswith("closed")
    assert g.check_contact(contact(7), [], [], now).allowed


# ---------- scheduler ----------
def test_daily_cap_is_enforced(tmp_path):
    store = Store(tmp_path / "t.db")
    g = ComplianceGuard(S)
    contacts = [contact(i) for i in range(1, 131)]
    plan = plan_daily_batch(contacts, store, g, utc("2026-12-07T03:00:00"), cap=100)
    assert len(plan.selected) == 100
    assert plan.skipped["over_daily_cap"] == 30


def test_daily_cap_counts_calls_already_placed_today(tmp_path):
    store = Store(tmp_path / "t.db")
    g = ComplianceGuard(S)
    contacts = [contact(i) for i in range(1, 131)]
    morning = utc("2026-12-07T02:00:00")  # 09:00 WIB
    for c in contacts[:60]:  # 60 real calls earlier today
        store.add_attempt(f"call-{c.contact_id}", c.contact_id, "masked", morning, False, "registered")
    plan = plan_daily_batch(contacts, store, g, utc("2026-12-07T06:00:00"), cap=100)  # 13:00 WIB, second run
    assert plan.already_today == 60
    assert len(plan.selected) == 40  # 60 + 40 = cap of 100 for the day
    nxt = plan_daily_batch(contacts, store, g, utc("2026-12-08T03:00:00"), cap=100)  # next day, fresh cap
    assert nxt.already_today == 0


# ---------- scoring ----------
def test_annuity_formula_known_value():
    # 100 juta, 12% per year, 1 year -> about 8,884,879 per month
    assert monthly_payment(100_000_000, 12, 1) == pytest.approx(8_884_879, rel=1e-4)


def test_savings_positive_when_rate_drops():
    est = estimate_savings(420_000_000, 11.5, 14, S["takeover_assumptions"])
    assert est.monthly_saving > 0
    assert est.switching_costs == pytest.approx(420_000_000 * 0.02 + 5_000_000)
    assert est.breakeven_months is not None


def test_score_tiers():
    hot = {"interest_level": "interested", "rate_type": "floating", "outstanding_principal_idr": 420e6,
           "current_rate_pct": 11.5, "remaining_tenor_years": 14}
    assert score_lead(hot, S)["tier"] == "HOT"
    assert score_lead({"opt_out": True}, S)["tier"] == "DO_NOT_CALL"
    assert score_lead({"has_active_kpr": False}, S)["tier"] == "NOT_ELIGIBLE"
    assert score_lead({"interest_level": "not_interested", "rate_type": "fixed"}, S)["tier"] == "COLD"
    low_rate = {**hot, "current_rate_pct": 7.6}  # tiny saving, costs dominate
    assert score_lead(low_rate, S)["tier"] == "WARM"


# ---------- extraction (LLM replaced by a stub) ----------
def test_extract_validates_and_retries():
    calls = {"n": 0}

    def fake_llm(messages):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"rate_type": "variable"}  # invalid enum -> forces one retry
        return {"has_active_kpr": True, "rate_type": "floating", "current_rate_pct": "11,5",
                "interest_level": "interested", "preferred_channel": "whatsapp", "opt_out": False,
                "summary_id": "Nasabah tertarik. Minta dihubungi via WhatsApp."}

    data = extract("User: ...", chat_json=fake_llm)
    assert calls["n"] == 2
    assert data["current_rate_pct"] == 11.5
    assert validate(data) == []


def test_outcome_mapping():
    e = normalize({"opt_out": True})
    assert outcome_from(e, score_lead(e, S)) == "opt_out"
    e = normalize({"reached_right_person": False})
    assert outcome_from(e, score_lead(e, S)) == "wrong_person"


def test_dry_run_is_default(monkeypatch):
    monkeypatch.delenv("ALLOW_LIVE_CALLS", raising=False)
    assert S.dry_run is True


def test_declined_is_final_and_callback_is_not():
    e = normalize({"interest_level": "not_interested", "consent_to_continue": False})
    assert outcome_from(e, score_lead(e, S)) == "declined"
    e = normalize({"consent_to_continue": False, "preferred_callback_time": "besok jam 10"})
    assert outcome_from(e, score_lead(e, S)) == "callback_requested"
    g = ComplianceGuard(S)
    assert g.check_contact(contact(8), [], ["declined"], utc("2026-12-07T03:00:00")).reason.startswith("closed")
