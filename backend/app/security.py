import hashlib, time
from collections import defaultdict, deque
from fastapi import HTTPException, Request
from security import sessions as marta_sessions, verify as marta_verify
from security.config import get_settings
from security.crypto import keyed_hash
from security import audit as marta_audit
from security.auth import require_role as require_marta_role
from . import config, db

# ---- rate limit (in-memory, per worker; IPs are not logged or stored) ----
_hits: dict = defaultdict(deque)

def rate_limit(n: int, window: int):
    def dep(request: Request):
        check_ip_rate_limit(request, n, window)
    return dep

def _hit_limit(key, n: int, window: int):
    if config.get("RATE_LIMIT", "on") == "off":
        return
    now, q = time.time(), _hits[key]
    while q and q[0] < now - window:
        q.popleft()
    if len(q) >= n:
        raise HTTPException(429, "Too many requests. Try later.")
    q.append(now)

def check_ip_rate_limit(request: Request, n: int, window: int):
    key = (request.scope["path"], request.client.host if request.client else "?")
    _hit_limit(key, n, window)

def contact_digest(contact: str) -> str:
    pepper = config.get("PEPPER")
    if not pepper:
        if config.demo():
            pepper = "dev-only-pepper"
        else:
            raise RuntimeError("PEPPER not set")
    return hashlib.sha256(pepper.encode() + _clean(contact).encode()).hexdigest()

def check_contact_rate_limit(contact: str, purpose: str, n: int, window: int):
    _hit_limit(("contact", purpose, contact_digest(contact)), n, window)

def in_cooldown(contact: str) -> bool:
    row = db.run("SELECT cooldown_until FROM l2_contact_controls WHERE contact_hash=?",
                 (contact_digest(contact),), one=True)
    return bool(row and row["cooldown_until"] > time.time())

def start_cooldown(contact: str):
    db.run("INSERT INTO l2_contact_controls(contact_hash,cooldown_until) VALUES(?,?) "
           "ON CONFLICT(contact_hash) DO UPDATE SET cooldown_until=excluded.cooldown_until",
           (contact_digest(contact), time.time() + 24 * 60 * 60))

def duplicate_action(contact: str) -> str:
    key, now = contact_digest(contact), time.time()
    def update(conn):
        row = conn.execute("SELECT duplicate_window_start,duplicate_count,temporary_limit_until "
                           "FROM l2_contact_controls WHERE contact_hash=?", (key,)).fetchone()
        if row and row["temporary_limit_until"] > now:
            return "limited"
        if not row or row["duplicate_window_start"] is None or row["duplicate_window_start"] <= now - 86400:
            conn.execute("INSERT INTO l2_contact_controls(contact_hash,duplicate_window_start,duplicate_count) "
                         "VALUES(?,?,1) ON CONFLICT(contact_hash) DO UPDATE SET "
                         "duplicate_window_start=excluded.duplicate_window_start,duplicate_count=1,"
                         "temporary_limit_until=0", (key, now))
            return "message"
        count = row["duplicate_count"] + 1
        if count == 2:
            action, temporary_limit_until = "limited", now + 15 * 60
        else:
            action, temporary_limit_until = "needs_senior_review", row["temporary_limit_until"]
        conn.execute("UPDATE l2_contact_controls SET duplicate_count=?,temporary_limit_until=? "
                     "WHERE contact_hash=?", (count, temporary_limit_until, key))
        return action
    return db.transaction(update)

def _clean(contact: str) -> str:
    return "".join(contact.split())

def _verification_fingerprint(contact: str) -> str:
    return keyed_hash(get_settings().identity_key, b"mishig-l2-contact", _clean(contact))

def start_verification(contact: str) -> tuple[str, str | None]:
    try:
        normalized = marta_verify.normalize_address("phone", _clean(contact))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    code = marta_verify.new_code()
    token = marta_sessions.create_session({
        "kind": "l2_contact_verification",
        "contact_hash": _verification_fingerprint(normalized),
        "otp": marta_verify.make_challenge("phone", code),
    })
    try:
        marta_verify.deliver("phone", normalized, code)
    except RuntimeError:
        marta_sessions.destroy_session(token)
        raise HTTPException(503, "Verification delivery is not configured.") from None
    demo_code = code if marta_verify.show_demo_code() else None
    return token, demo_code

def otp_sms(code: str) -> dict[str, str]:
    return {"sender": config.get("SMS_SENDER", "INFO"),
            "body": f"Your verification code is {code}. It expires in 10 minutes."}

def confirm_verification(contact: str, code: str, token: str | None) -> str | None:
    session = marta_sessions.get_session(token) if token else None
    if (not session or session.get("kind") != "l2_contact_verification"
            or session.get("contact_hash") != _verification_fingerprint(contact)):
        return None
    status, challenge = marta_verify.check_code(session.get("otp"), code)
    if status != "ok":
        if status == "bad":
            marta_sessions.update_session(token, otp=challenge)
        return None
    marta_sessions.update_session(token, otp=None, verified=True)
    return token

def token_ok(contact: str, token: str | None) -> bool:
    session = marta_sessions.get_session(token) if token else None
    return bool(session and session.get("kind") == "l2_contact_verification"
                and session.get("verified") is True
                and session.get("contact_hash") == _verification_fingerprint(contact))

require_role = require_marta_role
require_staff = require_marta_role("case_officer")

def audit(role: str | dict, action: str, ticket: str | None = None):
    """Use Marta's hash-chained log; never include contact details or addresses."""
    actor = role.get("username", role.get("role", "unknown")) if isinstance(role, dict) else role
    marta_audit.log_event(str(actor), action, ticket)
