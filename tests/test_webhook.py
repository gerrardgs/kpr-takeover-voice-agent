"""Webhook: signature check, duplicate delivery, opt-out goes to the do-not-call list."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def test_webhook_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("RETELL_API_KEY", "test_key")
    monkeypatch.delenv("SKIP_SIGNATURE_CHECK", raising=False)
    from fastapi.testclient import TestClient
    from retell.lib import webhook_auth

    import kpr_caller.pipeline as pipeline
    import kpr_caller.webhook as webhook
    from kpr_caller.extractor import normalize
    from kpr_caller.storage import Store

    webhook.store = Store(tmp_path / "wh.db")
    monkeypatch.setattr(pipeline, "DNC_PATH", tmp_path / "dnc.csv")
    monkeypatch.setattr(pipeline, "extract", lambda t, chat_json=None: normalize(
        {"opt_out": True, "summary_id": "Nasabah minta tidak dihubungi lagi."}))

    client = TestClient(webhook.app)
    body = json.dumps({"event": "call_analyzed", "call": {
        "call_id": "c1", "transcript": "Agent: Halo\nUser: Jangan telepon saya lagi.",
        "to_number": "+628000000099", "metadata": {"contact_id": "C0099"}}})

    assert client.post("/webhook", content=body, headers={"x-retell-signature": "bad"}).status_code == 401
    sig = webhook_auth.symmetric["sign"](body, "test_key")
    assert client.post("/webhook", content=body, headers={"x-retell-signature": sig}).status_code == 204
    assert client.post("/webhook", content=body, headers={"x-retell-signature": sig}).status_code == 204  # duplicate ignored

    results = webhook.store.all_results()
    assert len(results) == 1 and results[0]["score"]["tier"] == "DO_NOT_CALL"
    assert "+628000000099" in (tmp_path / "dnc.csv").read_text()


def test_failed_processing_can_be_retried(tmp_path, monkeypatch):
    monkeypatch.setenv("RETELL_API_KEY", "test_key")
    monkeypatch.delenv("SKIP_SIGNATURE_CHECK", raising=False)
    from fastapi.testclient import TestClient
    from retell.lib import webhook_auth

    import kpr_caller.pipeline as pipeline
    import kpr_caller.webhook as webhook
    from kpr_caller.extractor import normalize
    from kpr_caller.storage import Store

    webhook.store = Store(tmp_path / "wh2.db")
    monkeypatch.setattr(pipeline, "DNC_PATH", tmp_path / "dnc.csv")

    def broken(t, chat_json=None):
        raise ValueError("Extraction failed validation")

    monkeypatch.setattr(pipeline, "extract", broken)
    client = TestClient(webhook.app)
    body = json.dumps({"event": "call_analyzed", "call": {"call_id": "c2", "transcript": "Agent: Halo\nUser: Iya."}})
    sig = webhook_auth.symmetric["sign"](body, "test_key")
    assert client.post("/webhook", content=body, headers={"x-retell-signature": sig}).status_code == 204
    assert webhook.store.all_results() == []  # failed, nothing saved

    monkeypatch.setattr(pipeline, "extract", lambda t, chat_json=None: normalize({"summary_id": "ok"}))
    assert client.post("/webhook", content=body, headers={"x-retell-signature": sig}).status_code == 204
    assert len(webhook.store.all_results()) == 1  # the retry was processed, not dropped as a duplicate
