"""Tamper-evident audit log. Each entry's hash covers the previous entry's hash, so
editing or deleting a row in the middle breaks the chain and verify_chain() reports it.
It records who did what and when, NEVER report content.

Limit (say this honestly): deleting the newest rows is not detectable from the chain
alone. Publish or print `latest_hash` somewhere outside the database to anchor it.

Rule for callers: commit your own database changes BEFORE calling log_event(). It uses
its own connection so the log is written even if the main request later fails."""
import hashlib
from datetime import datetime, timezone

from .db import get_connection

GENESIS = "0" * 64


def _entry_hash(prev: str, ts: str, actor: str, action: str, case_id) -> str:
    raw = f"{prev}|{ts}|{actor}|{action}|{case_id or ''}"
    return hashlib.sha256(raw.encode()).hexdigest()


def log_event(actor: str, action: str, case_id=None) -> None:
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")  # one writer at a time keeps the chain in order
        row = conn.execute(
            "SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
        prev = row["entry_hash"] if row else GENESIS
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO audit_log (ts, actor, action, case_id, prev_hash, entry_hash) "
            "VALUES (?,?,?,?,?,?)",
            (ts, actor, action, case_id, prev, _entry_hash(prev, ts, actor, action, case_id)),
        )
        conn.commit()
    finally:
        conn.close()


def verify_chain() -> dict:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id").fetchall()
    finally:
        conn.close()
    prev = GENESIS
    for r in rows:
        expected = _entry_hash(r["prev_hash"], r["ts"], r["actor"], r["action"], r["case_id"])
        if r["prev_hash"] != prev or r["entry_hash"] != expected:
            return {"ok": False, "entries": len(rows), "first_bad_id": r["id"], "latest_hash": None}
        prev = r["entry_hash"]
    return {"ok": True, "entries": len(rows), "first_bad_id": None, "latest_hash": prev}
