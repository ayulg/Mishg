"""Secure storage functions. Hasu's routes (or the reference routes in routes.py) call
these; they never touch keys or encryption directly.

Key design in one paragraph:
  Every case has a random data key (DEK). The report, retaliation notes and evidence are
  encrypted with it. At Level 1 the DEK is wrapped only by a key derived from the
  survivor's access code, so staff and database thieves cannot read it. If the survivor
  consents (Level 2) a second copy of the DEK is wrapped by MASTER_KEY, and contact
  details are stored under a separate IDENTITY_KEY. Withdrawing consent deletes both."""
import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidTag

from .config import get_settings
from .crypto import decrypt, derive_kek, encrypt, new_key, receipt_signature, sha256_hex
from .passwords import (
    format_code, hash_secret, new_access_code, new_case_id,
    normalize_code, verify_secret_or_dummy,
)


def _aad(kind: str, case_id: str, extra: str = "") -> bytes:
    return f"{kind}:{case_id}:{extra}".encode()


# ---------- Level 1: private record ----------

def create_case(conn, report: str):
    """Returns (case_id, access_code_for_display, data_key). The access code is shown
    to the survivor once; only its Argon2 hash is stored."""
    case_id = new_case_id()
    while conn.execute("SELECT 1 FROM cases WHERE id=?", (case_id,)).fetchone():
        case_id = new_case_id()
    code = new_access_code()
    dek = new_key()
    salt = os.urandom(16)
    kek = derive_kek(code, salt)
    u_nonce, u_wrapped = encrypt(kek, dek, _aad("user-wrap", case_id))
    c_nonce, c_ct = encrypt(dek, report.encode(), _aad("content", case_id))
    conn.execute("INSERT INTO cases (id, access_hash) VALUES (?,?)", (case_id, hash_secret(code)))
    conn.execute(
        "INSERT INTO case_content (case_id, kdf_salt, user_wrapped_key, user_wrap_nonce, "
        "content_nonce, content_ct) VALUES (?,?,?,?,?,?)",
        (case_id, salt, u_wrapped, u_nonce, c_nonce, c_ct),
    )
    conn.commit()
    return case_id, format_code(code), dek


def unlock_case(conn, case_id: str, access_code: str):
    """Returns the data key if the code is right, otherwise None (same work either way)."""
    code = normalize_code(access_code)
    row = conn.execute(
        "SELECT c.access_hash, cc.kdf_salt, cc.user_wrapped_key, cc.user_wrap_nonce "
        "FROM cases c JOIN case_content cc ON cc.case_id = c.id WHERE c.id = ?",
        (case_id,),
    ).fetchone()
    ok = verify_secret_or_dummy(row["access_hash"] if row else None, code)
    if not row or not ok:
        return None
    kek = derive_kek(code, row["kdf_salt"])
    try:
        return decrypt(kek, row["user_wrap_nonce"], row["user_wrapped_key"], _aad("user-wrap", case_id))
    except InvalidTag:
        return None


def case_summary(conn, case_id: str) -> dict:
    r = conn.execute("SELECT id, level, status, created_at FROM cases WHERE id=?", (case_id,)).fetchone()
    return dict(r)


def read_report(conn, case_id: str, dek: bytes) -> str:
    r = conn.execute("SELECT content_nonce, content_ct FROM case_content WHERE case_id=?", (case_id,)).fetchone()
    return decrypt(dek, r["content_nonce"], r["content_ct"], _aad("content", case_id)).decode()


# ---------- retaliation log ----------

def add_retaliation(conn, case_id: str, dek: bytes, note: str, occurred_on):
    payload = json.dumps({"note": note, "occurred_on": occurred_on}).encode()
    nonce, ct = encrypt(dek, payload, _aad("retaliation", case_id))
    conn.execute("INSERT INTO retaliation_log (case_id, nonce, ct) VALUES (?,?,?)", (case_id, nonce, ct))
    conn.commit()


def list_retaliation(conn, case_id: str, dek: bytes) -> list:
    rows = conn.execute("SELECT id, nonce, ct, created_at FROM retaliation_log WHERE case_id=? ORDER BY id", (case_id,)).fetchall()
    out = []
    for r in rows:
        data = json.loads(decrypt(dek, r["nonce"], r["ct"], _aad("retaliation", case_id)))
        out.append({"id": r["id"], "logged_at": r["created_at"], **data})
    return out


# ---------- evidence ----------

def _receipt(sha: str, size: int, ts: str) -> str:
    return receipt_signature(get_settings().master_key, sha, size, ts)


def add_evidence(conn, case_id: str, dek: bytes, data: bytes, mime: str) -> dict:
    stored = secrets.token_hex(16) + ".bin"
    nonce, ct = encrypt(dek, data, _aad("evidence", case_id, stored))
    upload_dir = Path(get_settings().upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / stored).write_bytes(ct)
    sha = sha256_hex(data)  # hash of the ORIGINAL file
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cur = conn.execute(
        "INSERT INTO evidence (case_id, sha256, size_bytes, mime_type, stored_name, nonce, created_at) VALUES (?,?,?,?,?,?,?)",
        (case_id, sha, len(data), mime, stored, nonce, ts),
    )
    conn.commit()
    return {"id": cur.lastrowid, "sha256": sha, "size_bytes": len(data), "mime_type": mime,
            "timestamp": ts, "receipt": _receipt(sha, len(data), ts)}


def count_evidence(conn, case_id: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM evidence WHERE case_id=?", (case_id,)).fetchone()[0]


def list_evidence(conn, case_id: str) -> list:
    rows = conn.execute("SELECT id, sha256, size_bytes, mime_type, created_at FROM evidence WHERE case_id=? ORDER BY id", (case_id,)).fetchall()
    return [{"id": r["id"], "sha256": r["sha256"], "size_bytes": r["size_bytes"], "mime_type": r["mime_type"],
             "timestamp": r["created_at"], "receipt": _receipt(r["sha256"], r["size_bytes"], r["created_at"])}
            for r in rows]


def delete_case(conn, case_id: str) -> None:
    """Erase the case. The database rows go first (cascade), so even if a file could not
    be removed from disk it stays unreadable: its key no longer exists."""
    names = [r["stored_name"] for r in conn.execute("SELECT stored_name FROM evidence WHERE case_id=?", (case_id,))]
    conn.execute("DELETE FROM cases WHERE id=?", (case_id,))
    conn.commit()
    upload_dir = Path(get_settings().upload_dir)
    for name in names:
        try:
            (upload_dir / name).unlink()
        except FileNotFoundError:
            pass


def verify_evidence(conn, case_id: str, dek: bytes, evidence_id: int):
    r = conn.execute("SELECT * FROM evidence WHERE id=? AND case_id=?", (evidence_id, case_id)).fetchone()
    if not r:
        return None
    path = Path(get_settings().upload_dir) / r["stored_name"]
    try:
        data = decrypt(dek, r["nonce"], path.read_bytes(), _aad("evidence", case_id, r["stored_name"]))
    except FileNotFoundError:
        return {"id": evidence_id, "verified": False, "reason": "file_missing"}
    except InvalidTag:
        return {"id": evidence_id, "verified": False, "reason": "file_altered"}
    same = sha256_hex(data) == r["sha256"]
    return {"id": evidence_id, "verified": same, "sha256": r["sha256"], "reason": None if same else "hash_mismatch"}


# ---------- Level 2: sharing with the organization (consent) ----------

def share_with_organization(conn, case_id: str, dek: bytes, contact: str,
                            verified_via: str, fayda_hash: str | None = None) -> None:
    s = get_settings()
    if fayda_hash:
        row = conn.execute("SELECT case_id FROM fayda_links WHERE token_hash=?", (fayda_hash,)).fetchone()
        if row and row["case_id"] != case_id:
            raise ValueError("duplicate")  # this person already has an open request
        if not row:
            conn.execute("INSERT INTO fayda_links (token_hash, case_id) VALUES (?,?)", (fayda_hash, case_id))
    m_nonce, m_wrapped = encrypt(s.master_key, dek, _aad("master-wrap", case_id))
    payload = json.dumps({"contact": contact, "verified_via": verified_via}).encode()
    i_nonce, i_ct = encrypt(s.identity_key, payload, _aad("identity", case_id))
    conn.execute("UPDATE case_content SET master_wrapped_key=?, master_wrap_nonce=? WHERE case_id=?", (m_wrapped, m_nonce, case_id))
    conn.execute("INSERT OR REPLACE INTO identity_link (case_id, nonce, ct) VALUES (?,?,?)", (case_id, i_nonce, i_ct))
    conn.execute("UPDATE cases SET level=2, status='contact_requested', updated_at=datetime('now') WHERE id=?", (case_id,))
    conn.commit()


def withdraw_sharing(conn, case_id: str) -> None:
    conn.execute("UPDATE case_content SET master_wrapped_key=NULL, master_wrap_nonce=NULL WHERE case_id=?", (case_id,))
    conn.execute("DELETE FROM identity_link WHERE case_id=?", (case_id,))
    conn.execute("DELETE FROM fayda_links WHERE case_id=?", (case_id,))
    conn.execute("UPDATE cases SET level=1, status='open', assigned_officer_id=NULL, updated_at=datetime('now') WHERE id=?", (case_id,))
    conn.commit()


# ---------- staff side ----------

def staff_queue(conn, officer_id: int) -> list:
    rows = conn.execute(
        "SELECT id, level, status, created_at, assigned_officer_id FROM cases "
        "WHERE level >= 2 AND (assigned_officer_id IS NULL OR assigned_officer_id = ?) ORDER BY created_at",
        (officer_id,),
    ).fetchall()
    return [{"id": r["id"], "level": r["level"], "status": r["status"], "created_at": r["created_at"],
             "assigned_to_me": r["assigned_officer_id"] == officer_id} for r in rows]


def claim_case(conn, case_id: str, officer_id: int) -> bool:
    cur = conn.execute(
        "UPDATE cases SET assigned_officer_id=?, status='in_support', updated_at=datetime('now') "
        "WHERE id=? AND level>=2 AND assigned_officer_id IS NULL",
        (officer_id, case_id),
    )
    conn.commit()
    return cur.rowcount == 1


def open_case_as_officer(conn, case_id: str, officer_id: int) -> dict:
    """Only the ASSIGNED officer, and only while the survivor's consent stands."""
    s = get_settings()
    r = conn.execute(
        "SELECT c.level, c.assigned_officer_id, cc.master_wrapped_key, cc.master_wrap_nonce "
        "FROM cases c JOIN case_content cc ON cc.case_id=c.id WHERE c.id=?", (case_id,)).fetchone()
    if not r:
        raise LookupError("no such case")
    if r["level"] < 2 or r["master_wrapped_key"] is None or r["assigned_officer_id"] != officer_id:
        raise PermissionError("not shared with you")
    dek = decrypt(s.master_key, r["master_wrap_nonce"], r["master_wrapped_key"], _aad("master-wrap", case_id))
    ident = conn.execute("SELECT nonce, ct FROM identity_link WHERE case_id=?", (case_id,)).fetchone()
    contact = verified_via = None
    if ident:
        raw = decrypt(s.identity_key, ident["nonce"], ident["ct"], _aad("identity", case_id)).decode()
        try:
            obj = json.loads(raw)
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            contact, verified_via = obj.get("contact"), obj.get("verified_via")
        else:
            contact = raw
    return {
        "case": case_summary(conn, case_id),
        "report": read_report(conn, case_id, dek),
        "contact": contact,
        "verified_via": verified_via,
        "retaliation_log": list_retaliation(conn, case_id, dek),
        "evidence": list_evidence(conn, case_id),
    }
