# Setting up the voice agent in Retell (about 15 minutes)

1. Sign up at retellai.com. New accounts get free credits, which is enough for several test calls.
2. Create an agent with the single-prompt "Retell LLM" response engine.
3. Paste `agent/system_prompt_id.md` into the prompt box.
4. Language: choose Indonesian, or multilingual if Indonesian is not listed. Test the voice quality before recording demos.
5. Pick a voice that pronounces Indonesian clearly. Try two or three and keep the clearest one.
6. Make sure the end-call function is enabled, because the prompt ends each call with `end_call`.
7. Dynamic variables used by the prompt: `customer_name`, `company_name`, `consent_source`, `customer_timezone`.
   In the dashboard test panel, set them to demo values (for example customer_name = your own name).
8. Optional post-call analysis fields in the dashboard (our own extractor does not depend on them):
   `has_active_kpr` (boolean), `rate_type` (selector: fixed, floating, unknown), `interest_level`
   (selector: interested, maybe, not_interested, unknown), `opt_out` (boolean).
9. Webhook (optional): run `uvicorn kpr_caller.webhook:app --port 8000` with `PYTHONPATH=src`,
   expose it with a tunnel, and set `<public-url>/webhook` as the agent webhook URL.
   Without a public URL, use `python scripts/fetch_calls.py` after your test calls instead.
10. Make 3 to 5 web calls from the dashboard, playing different customers:
    interested with a floating rate, not interested, "jangan telepon lagi", worried about scams.
    Then run `python scripts/fetch_calls.py` to pull transcripts, extract data and score them.

Why web calls and not phone calls for the demo: numbers bought from Retell can only call US
destinations. Real calls to Indonesian numbers need your own telephony (SIP trunk / BYOC)
and a consented contact list. The code for batch phone calls is complete but stays in dry-run.
