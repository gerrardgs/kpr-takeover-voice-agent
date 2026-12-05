"""Thin Retell REST client with a hard dry-run switch.

Endpoints follow docs.retellai.com (checked December 2026):
- POST /v2/create-phone-call   (from_number, to_number, override_agent_id, metadata,
                                retell_llm_dynamic_variables, idempotency_key)
- GET  /v2/get-call/{call_id}
- POST /v3/list-calls
Auth: "Authorization: Bearer <RETELL_API_KEY>".
Note: numbers bought from Retell only dial US destinations. Calling Indonesian numbers
needs your own telephony (SIP trunk / BYOC). That is why this prototype demos with web calls.
"""
from __future__ import annotations

import os
import uuid
from typing import Any

import requests


class RetellClient:
    def __init__(self, settings):
        self.s = settings
        cfg = settings["retell"]
        self.base = cfg["api_base"].rstrip("/")
        self.paths = cfg
        self.api_key = os.getenv("RETELL_API_KEY", "")

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise RuntimeError("RETELL_API_KEY is not set")
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def create_phone_call(self, to_number: str, dynamic_vars: dict[str, str], metadata: dict[str, Any]) -> dict:
        idem = f"kpr-{metadata.get('contact_id', 'x')}-{uuid.uuid4().hex[:12]}"
        body = {
            "from_number": os.getenv("RETELL_FROM_NUMBER", ""),
            "to_number": to_number,
            "override_agent_id": os.getenv("RETELL_AGENT_ID", ""),
            "retell_llm_dynamic_variables": {k: str(v) for k, v in dynamic_vars.items()},
            "metadata": metadata,
            "idempotency_key": idem,
            "honor_internal_dnc": True,
        }
        if self.s.dry_run:
            return {"call_id": f"dryrun-{uuid.uuid4().hex[:10]}", "call_status": "dry_run", "request": {**body, "to_number": "<masked>"}}
        r = requests.post(self.base + self.paths["create_phone_call_path"], json=body, headers=self._headers(), timeout=20)
        r.raise_for_status()
        return r.json()

    def get_call(self, call_id: str) -> dict:
        r = requests.get(self.base + self.paths["get_call_path"].format(call_id=call_id), headers=self._headers(), timeout=20)
        r.raise_for_status()
        return r.json()

    def list_calls(self, limit: int = 20, agent_id: str | None = None) -> list[dict]:
        body: dict[str, Any] = {"limit": limit, "sort_order": "descending"}
        r = requests.post(self.base + self.paths["list_calls_path"], json=body, headers=self._headers(), timeout=20)
        r.raise_for_status()
        items = r.json().get("items", [])
        # Filter on our side to avoid depending on the exact filter syntax.
        return [c for c in items if not agent_id or c.get("agent_id") == agent_id]
