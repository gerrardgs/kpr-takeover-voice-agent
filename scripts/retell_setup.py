"""Create the Retell voice agent from the repo files, so the dashboard setup is reproducible.

What it does:
  1. Reads agent/system_prompt_id.md (prompt) and takes the fixed opening line from it.
  2. Creates a Retell LLM (POST /create-retell-llm): prompt, begin_message = fixed opening line,
     start_speaker = agent, end_call tool.
  3. Creates an agent (POST /create-agent): that LLM, your chosen voice, language id-ID,
     optional webhook URL.
  4. Writes RETELL_LLM_ID and RETELL_AGENT_ID into .env.

It never places a call. Phone numbers are not touched.

Usage:
  python scripts/retell_setup.py --list-voices            # pick a voice that sounds good in Indonesian
  python scripts/retell_setup.py --voice-id <voice_id>    # create LLM + agent
  python scripts/retell_setup.py --voice-id <id> --webhook-url https://<tunnel>/webhook
  python scripts/retell_setup.py --voice-id <id> --force  # create a new agent even if one is in .env

API shapes follow docs.retellai.com (checked December 2026). If Retell answers 4xx,
the error body is printed as-is so you can compare it with the docs.
"""
import argparse
import os
import re
import sys

import requests

import _bootstrap  # noqa: F401
from kpr_caller.config import ROOT, load_settings

API = "https://api.retellai.com"
ENV_PATH = ROOT / ".env"


def opening_line(prompt: str) -> str:
    """The fixed opening sentence the prompt tells the agent to say exactly."""
    m = re.search(r'persis:\s*\n\s*"(.+?)"', prompt, re.S)
    if not m:
        sys.exit("Could not find the fixed opening line in agent/system_prompt_id.md")
    return " ".join(m.group(1).split())


def headers() -> dict:
    key = os.getenv("RETELL_API_KEY", "").strip()
    if not key:
        sys.exit("RETELL_API_KEY is empty in .env (Retell dashboard > API Keys).")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def call(method: str, path: str, body: dict | None = None) -> dict | list:
    r = requests.request(method, API + path, headers=headers(), json=body, timeout=30)
    if r.status_code >= 400:
        sys.exit(f"Retell {method} {path} failed: HTTP {r.status_code}\n{r.text}")
    return r.json()


def set_env(key: str, value: str) -> None:
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    out, done = [], False
    for line in lines:
        if line.startswith(f"{key}="):
            out.append(f"{key}={value}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{key}={value}")
    ENV_PATH.write_text("\n".join(out) + "\n", encoding="utf-8")


def build_llm_body(prompt: str) -> dict:
    return {
        "general_prompt": prompt,
        "begin_message": opening_line(prompt),
        "start_speaker": "agent",
        "general_tools": [{"type": "end_call", "name": "end_call", "description": "End the call with user."}],
    }


def build_agent_body(llm_id: str, voice_id: str, webhook_url: str | None) -> dict:
    body = {
        "response_engine": {"type": "retell-llm", "llm_id": llm_id},
        "voice_id": voice_id,
        "agent_name": "Nara - KPR take over (prototype)",
        "language": "id-ID",
    }
    if webhook_url:
        body["webhook_url"] = webhook_url
    return body


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list-voices", action="store_true")
    ap.add_argument("--voice-id")
    ap.add_argument("--webhook-url")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    load_settings()  # loads .env

    if args.list_voices:
        for v in call("GET", "/list-voices"):
            print(f"{v.get('voice_id'):40} {v.get('voice_name', ''):25} {v.get('provider', ''):12} "
                  f"{v.get('gender', ''):7} {v.get('accent') or ''}")
        print("\nTip: play preview_audio_url in the dashboard and pick one that reads Indonesian numbers clearly.")
        return

    if not args.voice_id:
        sys.exit("Pass --voice-id (see --list-voices).")
    if os.getenv("RETELL_AGENT_ID") and not args.force:
        sys.exit(f"RETELL_AGENT_ID is already set ({os.getenv('RETELL_AGENT_ID')}). Use --force to create a new one.")

    prompt = (ROOT / "agent" / "system_prompt_id.md").read_text(encoding="utf-8")
    llm = call("POST", "/create-retell-llm", build_llm_body(prompt))
    llm_id = llm["llm_id"]
    agent = call("POST", "/create-agent", build_agent_body(llm_id, args.voice_id, args.webhook_url))
    agent_id = agent["agent_id"]
    set_env("RETELL_LLM_ID", llm_id)
    set_env("RETELL_AGENT_ID", agent_id)
    print(f"Created LLM {llm_id} and agent {agent_id} (language id-ID). Saved both to .env.")
    print("Begin message:", opening_line(prompt))
    print("Next: open the agent in the Retell dashboard, set the dynamic variables in the test panel, "
          "make the 3 web calls, then run: python scripts/fetch_calls.py")


if __name__ == "__main__":
    main()
