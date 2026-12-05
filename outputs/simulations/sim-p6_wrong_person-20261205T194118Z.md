# sim-p6_wrong_person-20261205T194118Z

Model: gemini-3.5-flash-lite

```
User: Halo?
Agent: Halo, apakah saya bicara dengan Dewi Lestari? Saya Nara, asisten AI dari Rumah123. Panggilan ini direkam untuk menjaga kualitas layanan. Saya menghubungi terkait formulir minat take over KPR untuk mencari cicilan yang lebih ringan. Apakah Dewi Lestari berkenan bicara sekitar dua menit?
User: Eh, maaf, Mbak Dewi-nya lagi nggak ada di rumah. Saya adiknya. Kalau soal KPR gitu-gitu saya kurang paham, Kak.
Agent: Baik, mohon maaf mengganggu waktunya. Kalau begitu saya tidak akan membahas soal KPR ini lebih lanjut, terima kasih banyak dan selamat beraktivitas.
```

```json
{
  "call_id": "sim-p6_wrong_person-20261205T194118Z",
  "outcome": "wrong_person",
  "extracted": {
    "reached_right_person": false,
    "consent_to_continue": false,
    "has_active_kpr": null,
    "bank_name": null,
    "kpr_age_years": null,
    "remaining_tenor_years": null,
    "outstanding_principal_idr": null,
    "current_rate_pct": null,
    "rate_type": "unknown",
    "monthly_installment_idr": null,
    "interest_level": "not_interested",
    "main_objection": "bukan orang yang dimaksud",
    "preferred_channel": "none",
    "preferred_callback_time": null,
    "opt_out": false,
    "wants_human": false,
    "suspected_scam_concern": false,
    "sensitive_data_mentioned": false,
    "summary_id": "Panggilan tidak tersambung dengan orang yang dituju karena dijawab oleh adiknya. Agen memutuskan untuk tidak melanjutkan pembahasan mengenai KPR."
  },
  "score": {
    "tier": "NOT_ELIGIBLE",
    "reasons": [
      "wrong person answered"
    ],
    "savings": null
  }
}
```
