# KPR Take Over Voice Agent (prototype)

Option B of the 99 Group AI Aptitude Challenge: a system that calls up to 100 users a day to ask
whether they want to refinance ("take over") their KPR to get a lower rate and a lighter installment.

This is a **prototype built to be safe by default**. It never dials a real number unless two
separate switches are turned on, and every call passes a compliance guard first.

## What it does

1. **Plans the day.** Reads a consented contact list, drops anyone without consent, on the
   do-not-call list, already closed, over the attempt limit, or outside the calling window
   in their own timezone (WIB, WITA, WIT). Picks at most 100.
2. **Calls through Retell.** A voice agent ("Nara") runs an Indonesian qualification script:
   AI and recording disclosure, permission to talk, active KPR, bank, how long the KPR has run,
   remaining tenor, remaining principal, fixed or floating rate, current installment, interest,
   and preferred follow-up channel and time.
3. **Understands the call.** After each call, a webhook (signed, deduplicated) sends the transcript
   to an LLM extractor that returns JSON validated against `agent/extraction_schema.json`.
4. **Triage for humans.** Estimates net saving after switching costs (annuity formula, assumptions
   in `config/settings.yaml`) and assigns a tier: HOT, WARM, COLD, NOT_ELIGIBLE or DO_NOT_CALL.
   Opt-outs are written to the do-not-call list automatically.
5. **Reports.** `outputs/leads.csv` and `outputs/report.md` for KPR specialists.

See `docs/architecture.md` for the system and dialogue diagrams.

## Safety and compliance design

| Risk | How the prototype handles it |
|---|---|
| Calling real people by accident | `dry_run: true` by default; live mode also needs `ALLOW_LIVE_CALLS=yes`; sample contacts (`SAMPLE...`) are never dialed live |
| Calling without consent | Contacts without recorded consent are skipped (`no_consent`) |
| Calling at the wrong time | Monday to Saturday, 08:00 to 18:00 in the contact's local time, never on Indonesian national holidays (python `holidays`) or configured extra dates; re-checked right before each dial |
| Harassment / repeated calls | Max 3 attempts, at least 24 hours apart, 100 calls per day cap |
| Customer says "stop" | Agent stops immediately; extractor flags `opt_out`; number is added to `data/dnc.csv`; Retell `honor_internal_dnc` is also set |
| Sensitive data | Agent never asks for NIK, account numbers, OTP or PIN, and stops the customer if they start sharing; phone numbers are masked in logs |
| False promises | Agent never quotes new rates, savings or approval; the savings estimate is for specialists only |
| Scam worries | Agent acknowledges, states it will never ask for secrets or payments, points to official channels |
| Wrong person answers | Agent ends politely without mentioning the KPR |
| Being honest about AI | Agent discloses it is an AI assistant and never claims to be human |
| Forged webhooks | `x-retell-signature` verified with the Retell SDK; duplicate deliveries ignored |

The calling window and consent rules follow the Indonesian telemarketing rules for financial
products (OJK). Rumah123 itself is a property platform, so in production the exact obligations
should be confirmed with the legal team and partner banks. This prototype applies them anyway.

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env          # add LLM_API_KEY (OpenAI or Gemini OpenAI-compatible)
python -m pytest -q           # 15 tests: compliance, scheduler, scoring, extraction, webhook
python scripts/make_sample_contacts.py
python scripts/run_daily.py --now 2026-12-07T03:00:00Z   # dry run on a Monday 10:00 WIB
python scripts/simulate.py    # agent vs 6 simulated customers, then extract + score + report
```

Voice demo: follow `docs/retell_setup.md`, make web calls from the Retell dashboard,
then `python scripts/fetch_calls.py`.

## Repository map

```
agent/system_prompt_id.md     Voice agent prompt (Bahasa Indonesia) with guardrails
agent/extraction_schema.json  JSON Schema for post-call extraction
agent/personas.yaml           6 simulated customers incl. opt-out, scam worry, wrong person
config/settings.yaml          Cap, attempts, calling window, Retell paths, savings assumptions
src/kpr_caller/               compliance, scheduler, retell_client, webhook, extractor, scoring,
                              simulator, pipeline, storage, report
scripts/                      run_daily, simulate, fetch_calls, report, make_sample_contacts
tests/                        unit tests + webhook test
docs/                         architecture and Retell setup
outputs/                      simulation transcripts, Retell call results, leads.csv, report.md
```

## Results

- **Simulation run (`gemini-3.5-flash-lite`, 6 personas):** 6 processed calls -> **2 HOT** (`p1_floating_interested` est. net saving Rp153,765,163; `p5_scam_worry` est. net saving Rp12,243,059), **0 WARM**, **1 COLD** (`p2_fixed_not_now`), **2 NOT_ELIGIBLE** (`p3_no_kpr`, `p6_wrong_person`), **1 DO_NOT_CALL** (`p4_opt_out`). See `outputs/simulations/`, `outputs/leads.csv`, and `outputs/report.md`.
- **Dry-run planner on 130 sample contacts:** Monday 10:00 WIB (`2026-12-07T03:00:00Z`): 100 selected, 10 skipped (`no_consent`), 2 skipped (`do_not_call`), 18 skipped (`over_daily_cap`). Sunday 10:00 WIB (`2026-12-06T03:00:00Z`): 0 selected (118 `outside_days`, 2 `do_not_call`, 10 `no_consent`).
- **Tests (`pytest -q`):** 15 passed.
- **Web calls in Retell:** `outputs/retell_calls/` (optional voice demo pending; text simulation covers all 6 personas).

## What went wrong and what I changed

- **Retell numbers only dial US destinations.** I planned to demo real phone calls to Indonesian
  numbers. The docs say numbers bought from Retell only support US destinations, so the demo uses
  web calls and text simulation, and live Indonesian calling is documented as a BYOC/SIP step.
- **SQLite crashed in the webhook.** The first webhook test failed with "SQLite objects created in a
  thread can only be used in that same thread", because FastAPI runs the background task on another
  thread. Fixed with a shared connection plus a lock, and added a regression test.
- **I do not trust the platform's built-in analysis alone.** Retell can extract post-call fields, but I
  run my own extractor with a JSON Schema and a retry, so the data contract is in the repo and testable.

## What I would do next

- Move from a single prompt to a state-based conversation flow so each step can be measured.
- A/B test the opening line; most drop-off in outbound calls happens in the first seconds.
- Replace the savings assumptions with live rates from partner banks and a specialist check.
- Add a callback scheduler that uses the time the customer asked for.
- Measure: connect rate, completion rate, opt-out rate, HOT leads per 100 calls, specialist acceptance.

## AI usage

- The voice agent is an LLM inside Retell, driven by `agent/system_prompt_id.md`.
- Extraction uses an LLM with `agent/extraction_schema.json` and the prompt in `src/kpr_caller/extractor.py`.
- Simulated customers are LLM role-play prompts in `agent/personas.yaml` + `src/kpr_caller/simulator.py`.
- The code was written with AI assistance (hybrid), then tested and adjusted by me.
