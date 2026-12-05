import sqlite3
from pathlib import Path
from . import config

_inited: set[str] = set()
SCHEMA = """
CREATE TABLE IF NOT EXISTS l2_requests(ticket TEXT PRIMARY KEY, lang TEXT, needs TEXT,
    tier TEXT, status TEXT, day TEXT, channel TEXT);
CREATE TABLE IF NOT EXISTS l2_contacts(ticket TEXT PRIMARY KEY, contact_enc BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS l2_contact_index(ticket TEXT PRIMARY KEY, contact_hash TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS l2_contact_index_hash ON l2_contact_index(contact_hash);
CREATE TABLE IF NOT EXISTS l2_contact_controls(
    contact_hash TEXT PRIMARY KEY, cooldown_until REAL NOT NULL DEFAULT 0,
    duplicate_window_start REAL, duplicate_count INTEGER NOT NULL DEFAULT 0,
    temporary_limit_until REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS l2_flags(ticket TEXT, flag TEXT, PRIMARY KEY(ticket, flag));
"""

REFERRAL_SCHEMA = """
CREATE TABLE referrals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT REFERENCES cases(id) ON DELETE CASCADE,
    ticket TEXT REFERENCES l2_requests(ticket) ON DELETE CASCADE,
    service_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'sent' CHECK(status IN ('sent','accepted','completed','declined')),
    day TEXT NOT NULL DEFAULT (date('now')),
    status_day TEXT NOT NULL DEFAULT (date('now')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK ((case_id IS NOT NULL AND ticket IS NULL) OR (case_id IS NULL AND ticket IS NOT NULL))
);
CREATE INDEX referrals_case_id_idx ON referrals(case_id);
CREATE INDEX referrals_ticket_idx ON referrals(ticket);
"""

def _path() -> str:
    return (config.get("DATABASE_PATH") or config.get("MISHIG_DB")
            or str(Path(__file__).resolve().parents[1] / "mishig_demo.db"))

def _initialize(c, p):
    if p in _inited:
        return
    c.executescript(SCHEMA)
    tables = {row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "l1_cases" in tables:
        legacy_count = c.execute("SELECT COUNT(*) FROM l1_cases").fetchone()[0]
        if legacy_count:
            raise RuntimeError(
                "Legacy L1 records exist in the old vault; preserve and migrate them with each survivor's access code before startup."
            )
        c.execute("DROP TABLE IF EXISTS l1_hashlog")
        c.execute("DROP TABLE l1_cases")
    referral_columns = {row[1] for row in c.execute("PRAGMA table_info(referrals)")}
    unified_referral_columns = {"case_id", "ticket", "service_id", "status", "day", "status_day"}
    if not unified_referral_columns.issubset(referral_columns):
        legacy_referrals = c.execute("SELECT * FROM referrals ORDER BY id").fetchall() if referral_columns else []
        if referral_columns:
            c.execute("ALTER TABLE referrals RENAME TO referrals_legacy")
        c.executescript(REFERRAL_SCHEMA)
        for row in legacy_referrals:
            fields = set(row.keys())
            case_id = row["case_id"] if "case_id" in fields else None
            ticket = row["ticket"] if "ticket" in fields else None
            service_id = str(row["service_id"])
            status = row["status"] if "status" in fields else "sent"
            if status not in {"sent", "accepted", "completed", "declined"}:
                status = "sent"
            day = row["day"] if "day" in fields else row["created_at"][:10]
            status_day = ((row["status_day"] or day) if "status_day" in fields
                          else row["updated_at"][:10] if "updated_at" in fields else day)
            created_at = row["created_at"] if "created_at" in fields else day
            updated_at = row["updated_at"] if "updated_at" in fields else status_day
            c.execute("INSERT INTO referrals(case_id,ticket,service_id,status,day,status_day,created_at,updated_at) "
                      "VALUES(?,?,?,?,?,?,?,?)",
                      (case_id, ticket, service_id, status, day, status_day, created_at, updated_at))
        if referral_columns:
            c.execute("DROP TABLE referrals_legacy")
    c.execute("CREATE INDEX IF NOT EXISTS referrals_case_id_idx ON referrals(case_id)")
    c.execute("CREATE INDEX IF NOT EXISTS referrals_ticket_idx ON referrals(ticket)")
    legacy_l2_columns = {row[1] for row in c.execute("PRAGMA table_info(l2_referrals)")}
    if legacy_l2_columns:
        for row in c.execute("SELECT * FROM l2_referrals ORDER BY id").fetchall():
            c.execute("INSERT INTO referrals(ticket,service_id,status,day,status_day) VALUES(?,?,?,?,?)",
                      (row["ticket"], row["service_id"], row["status"], row["day"], row["status_day"]))
        c.execute("DROP TABLE l2_referrals")
    request_columns = {row[1] for row in c.execute("PRAGMA table_info(l2_requests)")}
    if "contact" in request_columns:
        from .contact_store import encrypt_contact
        from .security import contact_digest
        old_rows = c.execute("SELECT * FROM l2_requests").fetchall()
        c.execute("ALTER TABLE l2_requests RENAME TO l2_requests_legacy")
        c.execute("""CREATE TABLE l2_requests(ticket TEXT PRIMARY KEY, lang TEXT, needs TEXT,
                   tier TEXT, status TEXT, day TEXT, channel TEXT)""")
        for row in old_rows:
            c.execute("INSERT INTO l2_requests VALUES(?,?,?,?,?,?,?)",
                      (row["ticket"], row["lang"], row["needs"], row["tier"],
                       row["status"], row["day"], row["channel"]))
            c.execute("INSERT OR REPLACE INTO l2_contacts(ticket,contact_enc) VALUES(?,?)",
                      (row["ticket"], encrypt_contact(row["ticket"], row["contact"])))
            c.execute("INSERT OR REPLACE INTO l2_contact_index(ticket,contact_hash) VALUES(?,?)",
                      (row["ticket"], contact_digest(row["contact"])))
            if row["triage_flag"]:
                c.execute("INSERT OR IGNORE INTO l2_flags(ticket,flag) VALUES(?,?)",
                          (row["ticket"], row["triage_flag"]))
        c.execute("DROP TABLE l2_requests_legacy")
    from .contact_store import decrypt_contact
    from .security import contact_digest
    missing_contact_hashes = c.execute(
        "SELECT ticket,contact_enc FROM l2_contacts WHERE ticket NOT IN "
        "(SELECT ticket FROM l2_contact_index)"
    ).fetchall()
    for row in missing_contact_hashes:
        contact = decrypt_contact(row["ticket"], row["contact_enc"])
        c.execute("INSERT OR IGNORE INTO l2_contact_index(ticket,contact_hash) VALUES(?,?)",
                  (row["ticket"], contact_digest(contact)))
    audit_columns = {row[1] for row in c.execute("PRAGMA table_info(audit)")}
    if audit_columns:
        from security.audit import GENESIS, _entry_hash
        latest = c.execute("SELECT entry_hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
        previous = latest["entry_hash"] if latest else GENESIS
        old_events = c.execute("SELECT * FROM audit ORDER BY id").fetchall()
        for event in old_events:
            actor = event["actor_role"]
            action = event["action"]
            case_id = event["ticket"] if "ticket" in event.keys() else None
            timestamp = event["day"]
            digest = _entry_hash(previous, timestamp, actor, action, case_id)
            c.execute("INSERT INTO audit_log(ts,actor,action,case_id,prev_hash,entry_hash) "
                      "VALUES(?,?,?,?,?,?)", (timestamp, actor, action, case_id, previous, digest))
            previous = digest
        c.execute("DROP TABLE audit")
    _inited.add(p)

def init_db():
    p = _path()
    c = sqlite3.connect(p, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        _initialize(c, p)
        c.commit()
    finally:
        c.close()

def transaction(operation):
    p = _path()
    c = sqlite3.connect(p, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        _initialize(c, p)
        c.commit()
        c.execute("BEGIN IMMEDIATE")
        result = operation(c)
        c.commit()
        return result
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()

def run(sql, args=(), one=False, all=False):
    p = _path()
    c = sqlite3.connect(p, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        _initialize(c, p)
        cur = c.execute(sql, args)
        c.commit()
        if one:
            r = cur.fetchone()
            return dict(r) if r else None
        if all:
            return [dict(r) for r in cur.fetchall()]
    finally:
        c.close()
