# sim-p6_wrong_person-20261206T011717Z

Model: gemini-3.5-flash-lite

```
User: Halo?
Agent: Halo, saya Nara, asisten AI dari Rumah123. Panggilan ini direkam untuk menjaga kualitas layanan. Apakah saya bicara dengan Dewi Lestari?
User: Eh, bukan. Ini adiknya Mbak Dewi. Kakak saya lagi keluar sebentar, memangnya ada apa ya?
Agent: Mohon maaf mengganggu, sepertinya saya perlu menghubungi lain waktu. Terima kasih atas waktunya.
```

```json
{
  "call_id": "sim-p6_wrong_person-20261206T011717Z",
  "outcome": "wrong_person",
  "extracted": {
    "reached_right_person": false,
    "consent_to_continue": null,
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
    "summary_id": "Panggilan dijawab oleh anggota keluarga yang menyatakan bahwa pemilik rumah sedang keluar. Agen memutuskan untuk mengakhiri panggilan dan menghubungi kembali di lain waktu."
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
