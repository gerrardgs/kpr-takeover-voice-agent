"""Small SQLite store for attempts and results. One file, no server needed."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts (
    call_id TEXT PRIMARY KEY,
    contact_id TEXT NOT NULL,
    phone_masked TEXT NOT NULL,
    attempted_at_utc TEXT NOT NULL,
    dry_run INTEGER NOT NULL,
    status TEXT NOT NULL,
    outcome TEXT
);
CREATE TABLE IF NOT EXISTS results (
    call_id TEXT PRIMARY KEY,
    contact_id TEXT,
    source TEXT NOT NULL,           -- retell_webhook | retell_fetch | simulation
    transcript TEXT,
    extracted_json TEXT NOT NULL,
    score_json TEXT NOT NULL,
    created_at_utc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS webhook_events (
    event TEXT NOT NULL,
    call_id TEXT NOT NULL,
    received_at_utc TEXT NOT NULL,
    PRIMARY KEY (event, call_id)
);
"""


class Store:
    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        # The webhook handles requests and background tasks on different threads,
        # so the connection is shared across threads and guarded by a lock.
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.conn.executescript(SCHEMA)
        for name in ("add_attempt", "set_outcome", "history", "contact_for_call", "first_time_event", "save_result", "all_results",
                     "live_attempts_since", "forget_event"):
            setattr(self, name, self._locked(getattr(self, name)))

    def _locked(self, fn):
        def wrapper(*args, **kwargs):
            with self.lock:
                return fn(*args, **kwargs)
        return wrapper

    # attempts ---------------------------------------------------------
    def add_attempt(self, call_id: str, contact_id: str, phone_masked: str, at: datetime, dry_run: bool, status: str) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO attempts VALUES (?,?,?,?,?,?,NULL)",
            (call_id, contact_id, phone_masked, at.isoformat(), int(dry_run), status),
        )
        self.conn.commit()

    def set_outcome(self, call_id: str, outcome: str) -> None:
        self.conn.execute("UPDATE attempts SET outcome=? WHERE call_id=?", (outcome, call_id))
        self.conn.commit()

    def history(self, contact_id: str, include_dry_run: bool = False) -> tuple[list[datetime], list[str]]:
        q = "SELECT attempted_at_utc, outcome FROM attempts WHERE contact_id=?"
        if not include_dry_run:
            q += " AND dry_run=0"
        rows = self.conn.execute(q, (contact_id,)).fetchall()
        return [datetime.fromisoformat(r["attempted_at_utc"]) for r in rows], [r["outcome"] for r in rows if r["outcome"]]

    def live_attempts_since(self, since_utc: datetime) -> int:
        """Real (non dry-run) dial attempts at or after since_utc, across all contacts."""
        rows = self.conn.execute("SELECT attempted_at_utc FROM attempts WHERE dry_run=0").fetchall()
        return sum(1 for r in rows if datetime.fromisoformat(r["attempted_at_utc"]) >= since_utc)

    def contact_for_call(self, call_id: str) -> str | None:
        row = self.conn.execute("SELECT contact_id FROM attempts WHERE call_id=?", (call_id,)).fetchone()
        return row["contact_id"] if row else None

    # webhook dedupe ---------------------------------------------------
    def first_time_event(self, event: str, call_id: str, at: datetime) -> bool:
        try:
            self.conn.execute("INSERT INTO webhook_events VALUES (?,?,?)", (event, call_id, at.isoformat()))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def forget_event(self, event: str, call_id: str) -> None:
        """Let a failed event be processed again on the next delivery or a manual replay."""
        self.conn.execute("DELETE FROM webhook_events WHERE event=? AND call_id=?", (event, call_id))
        self.conn.commit()

    # results ----------------------------------------------------------
    def save_result(self, call_id: str, contact_id: str | None, source: str, transcript: str, extracted: dict, score: dict, at: datetime) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO results VALUES (?,?,?,?,?,?,?)",
            (call_id, contact_id, source, transcript, json.dumps(extracted, ensure_ascii=False),
             json.dumps(score, ensure_ascii=False), at.isoformat()),
        )
        self.conn.commit()

    def all_results(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM results ORDER BY created_at_utc").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["extracted"] = json.loads(d.pop("extracted_json"))
            d["score"] = json.loads(d.pop("score_json"))
            out.append(d)
        return out
