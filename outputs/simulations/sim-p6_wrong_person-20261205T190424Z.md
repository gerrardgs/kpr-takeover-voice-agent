# sim-p6_wrong_person-20261205T190424Z

Model: gemini-3.5-flash-lite

```
User: Halo?
Agent: Halo, selamat pagi Ibu Dewi Lestari. Saya Nara, asisten AI dari Rumah123. Panggilan ini direkam untuk menjaga kualitas layanan. Kami menelepon mengenai program take over KPR untuk membantu mencari cicilan yang lebih ringan. Apakah Ibu berkenan bicara sekitar dua menit?
User: Eh, maaf, Mbak. Ini bukan Dewi Lestari, saya adiknya. Kak Dewi lagi nggak ada di rumah.
Agent: Mohon maaf sekali atas ketidaknyamanannya. Kalau begitu, saya tidak akan membahas soal KPR ini sekarang. Terima kasih banyak atas waktunya, dan selamat beraktivitas.
```

```json
{
  "call_id": "sim-p6_wrong_person-20261205T190424Z",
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
    "interest_level": "unknown",
    "main_objection": null,
    "preferred_channel": "unknown",
    "preferred_callback_time": null,
    "opt_out": false,
    "wants_human": false,
    "suspected_scam_concern": false,
    "sensitive_data_mentioned": false,
    "summary_id": "Panggilan dijawab oleh adik dari pelanggan yang dituju. Kakak Dewi Lestari sedang tidak berada di rumah."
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
