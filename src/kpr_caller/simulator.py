"""Text simulation: the real agent prompt talks to an LLM-played customer persona.

This lets us test the dialogue, guardrails, extraction and scoring safely,
without dialing anyone. Voice behaviour is tested separately with Retell web calls.
"""
from __future__ import annotations

from typing import Callable

from .config import read_text

END_TOKEN = "[END_CALL]"

SIM_NOTE = (
    "\n\n## Catatan simulasi teks\n"
    "Ini simulasi berbasis teks. Jawab hanya dengan kalimat yang akan kamu ucapkan. "
    f"Saat kamu akan memanggil end_call, tulis kalimat penutupmu lalu akhiri dengan {END_TOKEN}."
)

CUSTOMER_PROMPT = (
    "Kamu memerankan nasabah di sebuah panggilan telepon. Tetap dalam peran.\n"
    "Profil kamu:\n{brief}\n\n"
    "Aturan: jawab singkat seperti orang di telepon (1 sampai 2 kalimat), bahasa Indonesia sehari-hari, "
    "jangan mengarang fakta di luar profil, dan jangan menjelaskan bahwa kamu AI."
)


def render_agent_prompt(company_name: str, customer_name: str, consent_source: str, tz: str) -> str:
    prompt = read_text("agent/system_prompt_id.md")
    for k, v in {
        "{{company_name}}": company_name,
        "{{customer_name}}": customer_name,
        "{{consent_source}}": consent_source,
        "{{customer_timezone}}": tz,
    }.items():
        prompt = prompt.replace(k, v)
    return prompt + SIM_NOTE


def run_conversation(persona: dict, company_name: str, chat: Callable[..., str], max_turns: int = 14) -> str:
    agent_sys = render_agent_prompt(company_name, persona["name"], "formulir minat take over KPR di situs (simulasi)", "WIB")
    cust_sys = CUSTOMER_PROMPT.format(brief=persona["brief"].strip())
    lines: list[str] = []
    agent_msgs = [{"role": "system", "content": agent_sys}, {"role": "user", "content": "(Telepon tersambung. Nasabah mengangkat telepon dan berkata: Halo?)"}]
    cust_msgs = [{"role": "system", "content": cust_sys}]
    lines.append("User: Halo?")
    for _ in range(max_turns):
        agent_text = chat(agent_msgs, temperature=0.3).strip()
        ended = END_TOKEN in agent_text
        spoken = agent_text.replace(END_TOKEN, "").strip()
        lines.append(f"Agent: {spoken}")
        if ended:
            break
        agent_msgs.append({"role": "assistant", "content": agent_text})
        cust_msgs.append({"role": "user", "content": spoken})
        cust_text = chat(cust_msgs, temperature=0.7).strip()
        lines.append(f"User: {cust_text}")
        cust_msgs.append({"role": "assistant", "content": cust_text})
        agent_msgs.append({"role": "user", "content": cust_text})
    else:
        lines.append("[simulation stopped: max turns reached]")
    return "\n".join(lines)
