"""retell_setup.py builds the right payloads from the repo prompt (no network)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import retell_setup  # noqa: E402


def test_opening_line_is_taken_from_prompt():
    prompt = (ROOT / "agent" / "system_prompt_id.md").read_text(encoding="utf-8")
    line = retell_setup.opening_line(prompt)
    assert line.startswith("Halo, apakah saya bicara dengan {{customer_name}}?")
    assert "{{company_name}}" in line and "direkam" in line
    for word in ("pagi", "siang", "sore", "malam"):
        assert word not in line.lower()


def test_payloads():
    prompt = (ROOT / "agent" / "system_prompt_id.md").read_text(encoding="utf-8")
    llm = retell_setup.build_llm_body(prompt)
    assert llm["start_speaker"] == "agent"
    assert llm["general_tools"][0]["type"] == "end_call"
    agent = retell_setup.build_agent_body("llm_x", "voice_x", None)
    assert agent["response_engine"] == {"type": "retell-llm", "llm_id": "llm_x"}
    assert agent["language"] == "id-ID" and "webhook_url" not in agent
