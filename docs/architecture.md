# Architecture

```mermaid
flowchart LR
    A[Consented contact list CSV] --> B[Compliance guard<br/>consent, DNC, Mon-Sat 08-18 local,<br/>holidays, attempt limits]
    B --> C[Daily planner<br/>max 100 per day]
    C --> D{dry_run?}
    D -- yes --> E[Log would-be calls]
    D -- no, and ALLOW_LIVE_CALLS=yes --> F[Retell create-phone-call<br/>dynamic variables + metadata]
    F --> G[Voice agent 'Nara'<br/>Indonesian prompt + guardrails]
    G --> H[Retell webhook<br/>call_analyzed, signed]
    W[Web call demo from dashboard] --> I
    H --> I[LLM extractor<br/>JSON Schema validated, 1 retry]
    I --> J[Savings estimate + lead tier<br/>HOT / WARM / COLD / NOT_ELIGIBLE / DO_NOT_CALL]
    J --> K[(SQLite)]
    J -- opt-out --> L[Do-not-call list]
    K --> M[leads.csv + report.md<br/>for KPR specialists]
    S[Persona simulator<br/>LLM plays the customer] --> I
```

## Dialogue flow

```mermaid
stateDiagram-v2
    [*] --> Identity: fixed line, AI + recording disclosure, "am I speaking with ...?"
    Identity --> End: wrong person or unclear (fixed apology, topic never mentioned)
    Identity --> Purpose: identity confirmed
    Purpose --> End: busy / declines (ask callback time)
    Purpose --> HasKPR: fixed line, KPR take over purpose, ask for 2 minutes
    HasKPR --> End: no active KPR
    HasKPR --> Details: yes
    Details --> Interest: bank, age, remaining tenor, principal, rate type, installment
    Interest --> FollowUp: interested / maybe
    Interest --> End: not interested (ask main reason)
    FollowUp --> End: channel + time confirmed
    state "Any state" as Any
    Any --> End: opt-out, asks for human, scam worry handled
    End --> [*]: thank you + end_call
```
