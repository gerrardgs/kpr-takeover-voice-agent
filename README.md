# KPR Take Over Voice Agent (prototype)

Option B of the 99 Group AI Aptitude Challenge: a system that calls up to 100 users a day to ask
whether they want to refinance ("take over") their KPR to get a lower rate and a lighter installment.

This is a **prototype built to be safe by default**. It never dials a real number unless two
separate switches are turned on, and every call passes a compliance guard first.

## What it does

1. **Plans the day.** Reads a consented contact list, drops anyone without consent, on the
   do-not-call list, already closed, over the attempt limit, or outside the calling window
   in their own timezone (WIB, WITA, WIT). Picks at most 100 per calendar day (WIB), counting
   real calls already placed earlier that day.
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
| Harassment / repeated calls | Max 3 attempts, at least 24 hours apart, 100 calls per calendar day (WIB) across all runs; a customer who declines is not called again |
| Customer says "stop" | Agent stops immediately; extractor flags `opt_out`; number is added to `data/dnc.csv`; Retell `honor_internal_dnc` is also set |
| Sensitive data | Agent never asks for NIK, account numbers, OTP or PIN, and stops the customer if they start sharing; phone numbers are masked in logs |
| False promises | Agent never quotes new rates, savings or approval; the savings estimate is for specialists only |
| Scam worries | Agent acknowledges, states it will never ask for secrets or payments, points to official channels, and continues only if the customer agrees |
| Wrong person answers | The fixed opening asks "am I speaking with ...?" before any mention of the KPR; if it is someone else, a fixed apology ends the call and the topic is never stated |
| Being honest about AI | Agent discloses it is an AI assistant and never claims to be human |
| Forged webhooks | `x-retell-signature` verified with the Retell SDK; duplicate deliveries ignored; a delivery whose processing fails is released so it can be processed again |

The calling window and consent rules follow the Indonesian telemarketing rules for financial
products (OJK). Rumah123 itself is a property platform, so in production the exact obligations
should be confirmed with the legal team and partner banks. This prototype applies them anyway.

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env          # add LLM_API_KEY (OpenAI or Gemini OpenAI-compatible)
python -m pytest -q           # 20 tests: compliance, scheduler, scoring, extraction, webhook, Retell setup
python scripts/make_sample_contacts.py
python scripts/run_daily.py --now 2026-12-07T03:00:00Z   # dry run on a Monday 10:00 WIB
python scripts/simulate.py    # agent vs 6 simulated customers, then extract + score + report
```

Voice demo: create the Retell agent from the repo files (needs `RETELL_API_KEY` in `.env`; never places a call):

```bash
python scripts/retell_setup.py --list-voices
python scripts/retell_setup.py --voice-id <voice_id>   # saves RETELL_LLM_ID and RETELL_AGENT_ID to .env
```

Then make web calls from the Retell dashboard test panel and run `python scripts/fetch_calls.py`
(results go to `outputs/retell_calls/`). Manual dashboard steps: `docs/retell_setup.md`.

## Repository map

```
agent/system_prompt_id.md     Voice agent prompt (Bahasa Indonesia) with guardrails
agent/extraction_schema.json  JSON Schema for post-call extraction
agent/personas.yaml           6 simulated customers incl. opt-out, scam worry, wrong person
config/settings.yaml          Cap, attempts, calling window, Retell paths, savings assumptions
src/kpr_caller/               compliance, scheduler, retell_client, webhook, extractor, scoring,
                              simulator, pipeline, storage, report
scripts/                      run_daily, simulate, fetch_calls, retell_setup, report, make_sample_contacts
tests/                        unit tests + webhook test
docs/                         architecture and Retell setup
outputs/                      simulation transcripts (v4, plus v1/ to v3/), leads.csv, report.md
```

## Results

- **Simulation run v4 (`gemini-3.5-flash-lite`, 6 personas, latest):** 6 processed calls -> **1 HOT** (`p1_floating_interested`, est. net saving Rp153,765,163), **1 WARM** (`p5_scam_worry`, hedged "mungkin tertarik", asked for a human; no savings estimate because the call ended before KPR numbers, as intended), **1 COLD** (`p2_fixed_not_now`, outcome `declined`), **2 NOT_ELIGIBLE** (`p3_no_kpr`, `p6_wrong_person`), **1 DO_NOT_CALL** (`p4_opt_out`). See `outputs/simulations/`, `outputs/leads.csv`, and `outputs/report.md`. v4 was run on 2026-12-06 after the challenge submission, to test the identity-first opening (see "What went wrong").
- **Earlier runs, kept for comparison:** v1 (before any fixes) 2 HOT, 0 WARM, 1 COLD, 2 NOT_ELIGIBLE, 1 DO_NOT_CALL in `outputs/simulations/v1/`; v2 (extraction and prompt fixes) and v3 (fixed opening line, the version in the submission form) both 1 HOT, 1 WARM, 1 COLD, 2 NOT_ELIGIBLE, 1 DO_NOT_CALL in `outputs/simulations/v2/` and `outputs/simulations/v3/`.
- **Savings figures are illustrative:** they use a placeholder new rate (7.5%) and nominal, undiscounted totals. They are for specialist triage only, never said to customers.
- **Dry-run planner on 130 sample contacts:** Monday 10:00 WIB (`2026-12-07T03:00:00Z`): 100 selected, 10 skipped (`no_consent`), 2 skipped (`do_not_call`), 18 skipped (`over_daily_cap`). Sunday 10:00 WIB (`2026-12-06T03:00:00Z`): 0 selected (118 `outside_days`, 2 `do_not_call`, 10 `no_consent`).
- **Tests (`pytest -q`):** 20 passed.
- **Voice demo:** the Retell agent setup is documented in `docs/retell_setup.md`. Web-call recordings are not included in this submission.

## What went wrong and what I changed

- **Retell numbers only dial US destinations.** I planned to demo real phone calls to Indonesian
  numbers. The docs say numbers bought from Retell only support US destinations, so the demo uses
  web calls and text simulation, and live Indonesian calling is documented as a BYOC/SIP step.
- **SQLite crashed in the webhook.** The first webhook test failed with "SQLite objects created in a
  thread can only be used in that same thread", because FastAPI runs the background task on another
  thread. Fixed with a shared connection plus a lock, and added a regression test.
- **Extraction mislabeled a hedged answer.** In v1, Hendra (`p5_scam_worry`) said "ya mungkin saya
  tertarik", the extractor returned `interested`, and the lead became HOT instead of WARM, so a
  specialist could have prioritised the wrong lead. Added an explicit rule for hedged answers and
  re-ran the simulation. In v2 the extractor returned `maybe` and the lead is WARM.
- **The agent's text was not ready for a voice.** In v1 it said "selamat pagi/siang" and used markdown
  asterisks (`*take over*`), which a TTS voice would read aloud. It also once promised a "free"
  simulation that is not in its facts, and called a customer's installment "cukup tinggi". Tightened
  the prompt to plain spoken text, no judgement of the customer's finances, and no promises beyond
  the given facts. In v2 there are no asterisks, slashes, "gratis" or judgements.
- **The scam-worry path skipped steps.** In v1 the agent said it would not ask for secrets but went
  straight on, without pointing to an official channel or asking permission to continue. Made both
  mandatory, and made the switching-cost explanation mandatory before asking about interest.
  In v2 the agent points to the official Rumah123 site and asks "Apakah Bapak tetap bersedia
  melanjutkan" before going on.
- **Breakeven was rounded down.** 13.47 months was shown as 13. A breakeven point has to be rounded
  up, so it now uses `math.ceil` (14).
- **v2 still improvised the greeting and gave an assurance.** In v2 the agent opened with "selamat
  pagi" in two of six calls (wrong if the call happens at 17:00), and in the scam-worry call it said
  "saya pastikan proses ini aman", a guarantee it cannot back up. A rule that only forbids things was
  not strong enough, so for v3 the opening line is fixed text that the agent must say exactly, with
  no time-of-day greeting anywhere, and the scam-worry rule forbids guarantees ("pasti aman",
  "dijamin") and says to list only which data the agent will not ask for. In Retell the same line
  is set as the begin message, so the first greeting is not generated by the LLM at all
  (`docs/retell_setup.md`). In v3 all six calls opened with the exact line and there was no guarantee.
- **Design decision: a request for a human beats data completeness.** In v2 Hendra asked for a human
  right after the scam check, and the agent ended the call without collecting KPR numbers or
  explaining switching costs. This is intended: the customer is already suspicious, so respecting the
  request for a human outweighs data completeness; the specialist collects the numbers. The cost
  explanation is skipped because no offer was made.
- **What v3 still gets wrong (as observed, not re-run).** LLM output varies between runs, so I stopped
  iterating after v3 and record the remaining deviations here:
  - The opt-out call closed with "Terima kasih, selamat pagi." The opening is fixed now, but a
    time-of-day greeting can still appear in a closing line.
  - In the scam-worry call the agent no longer gave a guarantee, but this time it also did not point
    to an official channel, which it did in v2.
  - After confirming the human callback for Hendra, the agent asked one more KPR question instead of
    ending the call as the prompt says. Hendra volunteered his numbers, so v3 has a savings estimate
    for him; the intended behaviour is still to end the call.
- **A customer who declined could be called again.** The v3 audit found that a customer who declined
  (`p2_fixed_not_now`) was labelled `callback_requested`, which is not a stop outcome, so they could
  be called again up to 3 times. Added a `declined` outcome to the stop list and a regression test.
  The v3 simulation JSON for p2 still shows the old label because it was produced before the fix.
- **The opening revealed the KPR topic to whoever picked up.** A review after submission found that the v1 to v3
  opening named the "take over KPR" form before the customer confirmed who they were, so in `p6_wrong_person`
  the sister heard the topic, although the wrong-person rule says never to state it. The opening is now two fixed
  steps: identity first (AI and recording disclosure, "am I speaking with ...?"), purpose only after confirmation,
  and a fixed apology for anyone else. A test checks that the first line names no KPR, bank, form or installment.
  In v4 the wrong-person call ended with the fixed apology even after "memangnya ada apa ya?", and the agent no
  longer asked a question after Hendra asked for a human. Still observed in v4 (one run, not re-run): the opt-out
  call again closed with "selamat pagi", the scam-worry call again did not point to an official channel, and it
  called itself "asisten AI resmi dari Rumah123", an assurance that is not in its facts. Fixed-text lines held in
  every run; generated lines keep drifting, which is the case for a state-based flow (see "What I would do next").
- **The daily cap was per run, not per day.** A final code audit found that the planner capped each run
  at 100 but did not count calls already placed earlier the same day, so running it twice could dial
  200 people. It now subtracts real (non dry-run) calls since midnight WIB, with a regression test.
- **A failed webhook could lose a call.** The webhook acknowledges first and processes in the background,
  so if extraction failed the event was already marked as seen and a re-delivery was ignored. A failure
  is now logged, the call is marked `processing_failed`, and the event is released so it can be
  processed again (or pulled with `scripts/fetch_calls.py <call_id>`), with a regression test.
- **I do not trust the platform's built-in analysis alone.** Retell can extract post-call fields, but I
  run my own extractor with a JSON Schema and a retry, so the data contract is in the repo and testable.

## Reviewer Q&A

Likely review questions with answers tied to files and numbers in this repo: `docs/design_review_qa.md`.

## What I would do next

- Move from a single prompt to a state-based conversation flow so each step can be measured, and
  fixed lines (opening, opt-out, human callback) are spoken as fixed text instead of generated.
- Address the customer as "Bapak" or "Ibu" in the fixed opening instead of the full name, once the
  salutation is stored with the contact.
- A/B test the opening line; most drop-off in outbound calls happens in the first seconds.
- Replace the savings assumptions with live rates from partner banks and a specialist check.
- Add a callback scheduler that uses the time the customer asked for.
- Measure: connect rate, completion rate, opt-out rate, HOT leads per 100 calls, specialist acceptance.

## AI usage

- The voice agent is an LLM inside Retell, driven by `agent/system_prompt_id.md`.
- Extraction uses an LLM with `agent/extraction_schema.json` and the prompt in `src/kpr_caller/extractor.py`.
- Simulated customers are LLM role-play prompts in `agent/personas.yaml` + `src/kpr_caller/simulator.py`.
- The code was written with AI assistance (hybrid), then tested and adjusted by me.
