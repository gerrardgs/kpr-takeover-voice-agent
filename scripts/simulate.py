"""Run the agent prompt against simulated customer personas (text only), then extract, score and report.

Needs LLM_API_KEY (and optionally LLM_BASE_URL, LLM_MODEL) in .env.
Usage: python scripts/simulate.py            (all personas)
       python scripts/simulate.py p1_floating_interested p4_opt_out
"""
import json
import sys
from datetime import datetime, timezone

import yaml

import _bootstrap  # noqa: F401
from kpr_caller.config import ROOT, load_settings
from kpr_caller.llm import chat, chat_json, model_name
from kpr_caller.pipeline import process_transcript
from kpr_caller.report import write_reports
from kpr_caller.simulator import run_conversation
from kpr_caller.storage import Store


def main() -> None:
    settings = load_settings()
    personas = yaml.safe_load((ROOT / "agent" / "personas.yaml").read_text(encoding="utf-8"))
    wanted = set(sys.argv[1:])
    if wanted:
        personas = [p for p in personas if p["id"] in wanted]
    store = Store(ROOT / "outputs" / "calls.db")
    out_dir = ROOT / "outputs" / "simulations"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    for p in personas:
        print(f"== {p['id']} ({model_name()})")
        transcript = run_conversation(p, settings["company_name"], chat)
        call_id = f"sim-{p['id']}-{stamp}"
        store.add_attempt(call_id, p["id"], "simulation", datetime.now(timezone.utc), True, "simulated")
        result = process_transcript(store, settings, call_id, p["id"], transcript, "simulation", chat_json=chat_json)
        record = {"persona": p, "model": model_name(), "transcript": transcript, **result}
        (out_dir / f"{call_id}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        (out_dir / f"{call_id}.md").write_text(f"# {call_id}\n\nModel: {model_name()}\n\n```\n{transcript}\n```\n\n"
                                               f"```json\n{json.dumps(result, ensure_ascii=False, indent=2)}\n```\n", encoding="utf-8")
        print(transcript)
        print(f"-> outcome={result['outcome']} tier={result['score']['tier']}\n")

    csv_path, md_path = write_reports(store.all_results(), ROOT / "outputs")
    print(f"Reports: {csv_path} {md_path}")


if __name__ == "__main__":
    main()
