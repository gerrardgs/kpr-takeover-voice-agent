# Design review Q&A

Questions a reviewer is likely to ask about this prototype, answered from what is in the repo. Every number
below can be checked in the file it points to. Where something is a plan or an assumption, it says so.

## 1. Scope and approach

**What does the system do, end to end?**
It plans up to 100 consented calls per calendar day, places them through Retell (dry-run by default), lets an
Indonesian voice agent qualify the customer, extracts the call into validated JSON, estimates savings, assigns a
lead tier, and writes `outputs/leads.csv` and `outputs/report.md` for human KPR specialists.
See `README.md` and `docs/architecture.md`.

**Why are there no recorded phone calls?**
Numbers bought from Retell only dial US destinations, and calling real Indonesian users needs recorded consent
and our own telephony (SIP/BYOC). The phone path is built and tested in dry-run; the conversation is tested with
an LLM-played customer (`scripts/simulate.py`). Web calls from the Retell dashboard are possible with
`scripts/retell_setup.py` and `scripts/fetch_calls.py`, but none are included.

**Why Retell instead of building the voice stack?**
It gives telephony, speech recognition, TTS, turn-taking, end-call and transfer tools behind one API, so the
prototype could focus on compliance, dialogue rules and lead quality. The agent prompt and settings live in the
repo, and `scripts/retell_setup.py` recreates the agent from them.

**Why does a voice agent only qualify and never sell?**
A KPR take over has real costs (early repayment penalty, provision, appraisal, notary) and the final rate depends
on the bank. Quoting rates or savings by phone would be a promise the agent cannot keep, so it hands a qualified
lead to a human specialist.

## 2. Compliance and safety

**Which rules does the calling window follow?**
Monday to Saturday, 08:00 to 18:00 in the contact's own timezone (WIB, WITA, WIT), never on Indonesian national
holidays (python `holidays`) or on configured extra dates such as cuti bersama. This follows the OJK consumer
protection rule for offering financial products by personal communication (POJK 22/2023). Rumah123 is a property
platform, so the exact obligations should be confirmed with legal and partner banks; the prototype applies them anyway.
See `config/settings.yaml` and `src/kpr_caller/compliance.py`.

**How is the 100 calls per day limit enforced?**
Per calendar day in WIB, across runs. The planner subtracts real (non dry-run) calls already placed since midnight
WIB, so running it twice in one day cannot exceed 100. This was a bug in the submitted version (the cap was per run)
and is fixed with a regression test (`tests/test_core.py::test_daily_cap_counts_calls_already_placed_today`).

**How do you stop repeated calls to the same person?**
At most 3 attempts per contact, at least 24 hours apart, and no further calls after a final outcome:
`opt_out`, `completed`, `declined`, `not_eligible`, `wrong_person`.

**What happens when a customer says "jangan telepon lagi"?**
The agent apologises, confirms, and ends the call without persuading. The extractor sets `opt_out`, the tier
becomes DO_NOT_CALL, the number is appended to `data/dnc.csv`, and Retell's `honor_internal_dnc` is set on every
outbound call. Opt-out ended in one agent turn in all four simulation runs.

**What stops the system from calling a real person by accident?**
Two switches: `dry_run: true` in `config/settings.yaml` and `ALLOW_LIVE_CALLS=yes` in the environment. Live mode
needs both. Sample contacts (consent source starting with `SAMPLE`) are never dialed live.

**What if someone other than the customer answers?**
The opening is two fixed steps. Step 1 discloses the AI and the recording and asks "am I speaking with ...?" without
naming the KPR, a bank or the form. Only after confirmation does step 2 state the purpose. Anyone else gets a fixed
apology and the call ends. Versions v1 to v3 named the KPR form in the first sentence, which broke this rule; the
fix was found after submission, tested in v4 and covered by `tests/test_retell_setup.py`.

**How is sensitive data handled?**
The agent never asks for NIK, KTP, account or card numbers, PIN, OTP, passwords or document photos, and stops the
customer if they start sharing (`sensitive_data_mentioned` is flagged). Phone numbers are masked in logs
(`mask_phone`). `.env` and `outputs/calls.db` are gitignored.

**Is the agent honest about being an AI?**
Yes. The first sentence says "asisten AI" and the prompt forbids claiming to be human.

**How are scam worries handled?**
The agent acknowledges the worry, says it will not ask for secrets or payments, suggests checking through official
Rumah123 channels, and continues only if the customer agrees. It must not give guarantees such as "pasti aman".
In practice the official-channel suggestion appeared in v2 but not in v3 or v4, and v4 called itself "asisten AI
resmi", an unbacked assurance. Both are documented in the README.

**What if the webhook is forged or delivered twice?**
`x-retell-signature` is verified with the Retell SDK, and a `(event, call_id)` table ignores duplicate deliveries.
If background processing fails (for example the LLM returns invalid JSON twice), the call is marked
`processing_failed` and the event is released so a re-delivery or `scripts/fetch_calls.py <call_id>` can process it.

## 3. Conversation design

**Why a fixed opening line?**
In v2 the generated greeting said "selamat pagi" in two of six calls, which is wrong at 17:00. A rule that only
forbids things did not hold, so the opening became fixed text (6 of 6 exact in v3 and v4) and is also set as the
Retell begin message so the LLM does not generate it at all.

**Why one question per turn and under three minutes?**
Phone attention is short and speech recognition is less reliable on long answers. Short turns also make
opt-out and "I am busy" easy to say early.

**Why does the agent explain switching costs before asking about interest?**
Interest without the costs is not informed interest. The explanation (penalty, provision, appraisal, notary)
comes before the question, even if the customer already sounds interested.

**Customer asks for a human: why end the call instead of collecting the numbers?**
Tier does not depend on the numbers: `score_lead` sets HOT or WARM from `interest_level`; the numbers only feed the
specialist-only savings estimate. Ending the call costs ranking precision inside a tier, which the specialist
recovers on the callback. Pushing a customer who just raised a scam worry risks an opt-out or complaint, which is
permanent. A request for a human is not a withdrawal of consent under POJK 22/2023, so this is a trust decision, not
a legal one. In v3 the agent still asked one more question; in v4 it ended the call as intended.

**What would make you reverse that default?**
Evidence, not intuition: callbacks to "wants human" leads often failing to connect, or specialist capacity too low
to work unranked WARM leads. The change would be one optional, permission-based question that stops at the first
hesitation, shipped only if an A/B test shows no rise in opt-outs. With phone numbers, Retell's warm transfer can
hand the customer to a person during the call (it does not work on web calls).

**Why not let the agent quote an estimated saving to motivate the customer?**
The estimate uses a placeholder 7.5% rate and nominal, undiscounted totals. It is a triage signal for specialists,
not a number a customer should hear.

## 4. Testing and iteration

**How did you test without real calls?**
`scripts/simulate.py` runs the real agent prompt against six LLM-played personas (interested floating, fixed not now,
no KPR, opt-out, scam worry, wrong person), then extracts, scores and reports. Agent temperature 0.3, customer 0.7,
at most 14 turns.

**What changed between v1, v2, v3 and v4?**
v1 to v2: hedged "mungkin" was extracted as `interested` (fixed with an explicit rule), TTS-unsafe text (slashes,
asterisks), a "free" promise and a judgement of the customer's finances were removed, and the scam path gained an
official-channel step and a permission question. v2 to v3: fixed opening line, no guarantees. v3 to v4: identity-first
opening (privacy fix). All runs are kept in `outputs/simulations/v1` to `v3` and the latest in `outputs/simulations/`.

**How did you decide v3 was good enough to stop?**
I set the stop rule before running v3. Hard rules held in every run (opt-out in one turn, no sensitive-data request,
correct tiers). With one run of six personas per version, the v2 and v3 soft-violation counts (3 each) are within
run-to-run noise, so more prompt edits would have tuned the prompt to one simulator sample. v4 is not a style
iteration: it tests a privacy fix found after submission.

**What would show that a single prompt cannot be saved?**
The v2 to v3 pattern: the soft-violation count stayed at 3 but changed shape (two fixed, one regression, one new).
The metric I would use is per-rule pass rate over about 20 runs per persona (a plan, not yet run). If a hard rule
fails at all, or two consecutive edits trade one violation for another, that rule moves into fixed text or a state
transition. In every run so far, fixed-text lines held and generated lines drifted.

**Isn't testing against an LLM customer circular?**
Partly. The simulator follows its brief, so it does not test accents, noise, interruptions or speech recognition
errors, and it introduces its own artefacts (the simulated customers write asterisks, and in a smoke test outside
the recorded runs the agent copied them). It is good for
rule coverage and regressions, not for real-world performance.

**How many tests are there and what do they cover?**
20: phone normalisation, calling window (days, hours, holidays, timezones), consent, DNC, attempt limits, daily cap
per run and per day, annuity formula, savings, tiers, extraction validation and retry, outcome mapping including
`declined`, dry-run default, webhook signature, dedupe, DNC on opt-out, retry after failure, and the Retell setup
payloads including the privacy check on the first line.

## 5. Data, extraction and scoring

**Why your own extractor instead of Retell's post-call analysis?**
The data contract (`agent/extraction_schema.json`, 19 fields, 8 required) lives in the repo, is validated with
JSON Schema, retried once with the errors when invalid, and can be unit-tested. Retell's analysis is optional extra.

**How is "maybe" separated from "interested"?**
An explicit rule in the extraction prompt: "interested" only for a clear yes ("boleh", "mau", "iya tertarik");
hedged answers ("mungkin", "lihat dulu", "kalau memang bisa", "nanti saya pikir") are "maybe". This fixed the v1
error where Hendra became HOT.

**How are tiers assigned?**
DO_NOT_CALL on opt-out; NOT_ELIGIBLE for wrong person or no active KPR; HOT if interested and the estimated net saving
is at least Rp10,000,000 or unknown; WARM for "maybe", for "interested" below the floor, or for a floating rate unless
not interested; otherwise COLD. A HOT lead with zero or negative net saving is demoted to WARM.
See `src/kpr_caller/scoring.py` and `config/settings.yaml`.

**How is the saving estimated?**
Annuity monthly payment at the current rate versus a placeholder 7.5%, over the remaining tenor. Switching costs are
1% early repayment penalty + 1% provision on the principal + Rp5,000,000 fixed costs. Breakeven months are rounded up
(`math.ceil`). Example `p1_floating_interested`: Rp420 million, 11.5%, 14 years: Rp5,040,233 to Rp4,045,202 per month,
costs Rp13,400,000, net Rp153,765,163 over the tenor, breakeven 14 months.

**What are the weaknesses of that estimate?**
Placeholder rate, nominal totals without discounting, no rate reset after a promo period, rough fixed costs. It is
for ordering leads only. Next step: live rates from partner banks and a specialist check.

## 6. Production and next steps

**What would you build next?**
A state-based conversation flow so hard rules are fixed text or forced tool calls; per-rule pass rates over repeated
runs; an A/B test of the opening; live partner-bank rates; a callback scheduler that uses the time the customer
asked for; and metrics per 100 calls: connect rate, completion, opt-out rate, HOT leads, specialist acceptance.

**What would you need before calling real customers?**
Legal confirmation of the OJK obligations for Rumah123 and its partner banks, a consented contact source, Indonesian
telephony (SIP/BYOC), a real web call or phone pilot to tune voice and speech recognition, and a human review of the
first batch of transcripts.

**How was AI used to build this?**
The voice agent, extractor and simulated customers are LLM calls with prompts in the repo. The code was written with
AI assistance, then run, tested, debugged and audited by me across four simulation runs and a final code audit.
