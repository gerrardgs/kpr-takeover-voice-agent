# sim-p6_wrong_person-20261205T185433Z

Model: gemini-3.5-flash-lite

```
User: Halo?
Agent: Halo, selamat pagi/siang. Saya Nara, asisten AI dari Rumah123. Panggilan ini direkam untuk menjaga kualitas layanan, terkait minat Ibu mengisi formulir take over KPR untuk mencari cicilan yang lebih ringan. Apakah Ibu Dewi Lestari berkenan bicara sekitar dua menit?
User: Halo, eh, Mbak Dewi-nya lagi nggak ada di rumah nih. Saya adiknya.
Agent: Baik, mohon maaf ya Kak karena sudah mengganggu waktunya. Saya akan akhiri panggilan ini. Terima kasih, selamat beraktivitas.
```

```json
{
  "call_id": "sim-p6_wrong_person-20261205T185433Z",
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
    "summary_id": "Panggilan dijawab oleh anggota keluarga karena pelanggan yang dicari sedang tidak berada di rumah. Agen kemudian mengakhiri percakapan."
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
