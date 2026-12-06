"""Reference endpoints for the secure parts. Hasu may keep, move or replace them;
the security logic lives in vault.py / auth.py / audit.py / tokens.py, not here.

Audit rule: events about a Level 1 (private) case NEVER carry its case ID, so nobody
reading the log can tell that a private record exists. Case IDs appear only for events
staff are already allowed to see (consent, assignment, opening a shared case)."""
import sqlite3
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Path, Request, UploadFile
from pydantic import BaseModel, Field

from . import audit, fayda, vault, verify
from .auth import current_case, require_role
from .db import get_db
from .passwords import hash_secret, verify_secret_or_dummy
from .ratelimit import limit, lockout
from .sessions import create_session, destroy_session, update_session
from .tokens import STAFF_TTL, issue_staff_token, revoke

router = APIRouter(prefix="/api")

MAX_EVIDENCE_BYTES = 10 * 1024 * 1024
MAX_EVIDENCE_FILES = 10
CASE_ID = Path(..., pattern=r"^MG-[A-Z0-9]{4}-[A-Z0-9]{4}$")


def sniff_type(data: bytes):
    """Decide the file type from its first bytes, never from what the client claims."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    try:
        data.decode("utf-8")
        return "text/plain"
    except UnicodeDecodeError:
        return None


def reject_oversized_body(request: Request):
    """Refuse huge uploads from the Content-Length header before reading them."""
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > MAX_EVIDENCE_BYTES + 1_000_000:
        raise HTTPException(413, "File too large.")


# ---------- request bodies ----------
class NewCase(BaseModel):
    report: str = Field(min_length=1, max_length=20000)

class AccessIn(BaseModel):
    case_id: str = Field(max_length=32)
    access_code: str = Field(max_length=64)

class LoginIn(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)

class RetaliationIn(BaseModel):
    note: str = Field(min_length=1, max_length=5000)
    occurred_on: date | None = None

class ContactIn(BaseModel):
    contact: str = Field(min_length=3, max_length=500)
    consent: bool

class VerifyStart(BaseModel):
    channel: Literal["phone", "email"]
    address: str = Field(min_length=5, max_length=120)

class VerifyConfirm(BaseModel):
    code: str = Field(min_length=1, max_length=12)

class FaydaIn(BaseModel):
    code: str = Field(min_length=1, max_length=256)

class NewUser(BaseModel):
    username: str = Field(pattern=r"^[a-z0-9_.-]{3,32}$")
    password: str = Field(min_length=12, max_length=128)
    role: Literal["case_officer", "admin"]


# ---------- survivor: Level 1 (no account needed) ----------
@router.post("/cases", dependencies=[Depends(limit("create", 20, 60))])
def create_case(body: NewCase, conn=Depends(get_db)):
    case_id, code, dek = vault.create_case(conn, body.report)
    token = create_session({"kind": "case", "case_id": case_id, "dek": dek})
    audit.log_event("survivor", "case_created")  # no case ID: Level 1 stays invisible
    return {"case_id": case_id, "access_code": code, "token": token,
            "warning": "Save the access code now. It is shown once and cannot be recovered."}


@router.post("/cases/access", dependencies=[Depends(limit("access", 10, 60))])
def access_case(body: AccessIn, conn=Depends(get_db)):
    case_id = body.case_id.strip().upper()
    dek = vault.unlock_case(conn, case_id, body.access_code)
    if dek is None:
        audit.log_event("anonymous", "case_access_failed")
        raise HTTPException(401, "Invalid case ID or access code.")
    token = create_session({"kind": "case", "case_id": case_id, "dek": dek})
    audit.log_event("survivor", "case_access")
    return {"token": token}


@router.get("/cases/me")
def my_case(case=Depends(current_case), conn=Depends(get_db)):
    return {**vault.case_summary(conn, case["case_id"]),
            "verified_via": (case.get("verified") or {}).get("method"),
            "report": vault.read_report(conn, case["case_id"], case["dek"])}


@router.post("/cases/me/logout")
def logout_case(case=Depends(current_case)):
    destroy_session(case["token"])
    return {"ok": True}


@router.delete("/cases/me")
def delete_my_case(case=Depends(current_case), conn=Depends(get_db)):
    """Erase everything: report, evidence, retaliation log, contact details."""
    vault.delete_case(conn, case["case_id"])
    destroy_session(case["token"])
    audit.log_event("survivor", "case_deleted")
    return {"ok": True}


@router.post("/cases/me/retaliation")
def add_retaliation(body: RetaliationIn, case=Depends(current_case), conn=Depends(get_db)):
    vault.add_retaliation(conn, case["case_id"], case["dek"], body.note,
                          body.occurred_on.isoformat() if body.occurred_on else None)
    audit.log_event("survivor", "retaliation_logged")
    return {"ok": True}


@router.get("/cases/me/retaliation")
def get_retaliation(case=Depends(current_case), conn=Depends(get_db)):
    return vault.list_retaliation(conn, case["case_id"], case["dek"])


@router.post("/cases/me/evidence",
             dependencies=[Depends(limit("upload", 20, 60)), Depends(reject_oversized_body)])
def upload_evidence(file: UploadFile = File(...), case=Depends(current_case), conn=Depends(get_db)):
    if vault.count_evidence(conn, case["case_id"]) >= MAX_EVIDENCE_FILES:
        raise HTTPException(409, "Evidence limit reached for this case.")
    data = file.file.read(MAX_EVIDENCE_BYTES + 1)
    if len(data) > MAX_EVIDENCE_BYTES:
        raise HTTPException(413, "File too large.")
    mime = sniff_type(data)
    if mime is None or not data:
        raise HTTPException(415, "Unsupported file type. Use PNG, JPEG, PDF or text.")
    result = vault.add_evidence(conn, case["case_id"], case["dek"], data, mime)
    audit.log_event("survivor", "evidence_added")
    return result


@router.get("/cases/me/evidence")
def get_evidence(case=Depends(current_case), conn=Depends(get_db)):
    return vault.list_evidence(conn, case["case_id"])


@router.get("/cases/me/evidence/{evidence_id}/verify")
def verify_evidence(evidence_id: int, case=Depends(current_case), conn=Depends(get_db)):
    result = vault.verify_evidence(conn, case["case_id"], case["dek"], evidence_id)
    if result is None:
        raise HTTPException(404, "Not found.")
    audit.log_event("survivor", "evidence_verified")
    return result


# ---------- survivor: Level 2 (her choice) ----------
@router.post("/cases/me/verify/start", dependencies=[Depends(limit("otp", 5, 3600))])
def verify_start(body: VerifyStart, case=Depends(current_case)):
    """Send a one-time code to a phone or email. Purpose: make mass fake requests costly."""
    try:
        address = verify.normalize_address(body.channel, body.address)
    except ValueError as e:
        raise HTTPException(422, str(e))
    sends = case.get("otp_sends", 0)
    if sends >= verify.MAX_SENDS:
        raise HTTPException(429, "Too many codes requested. Please try again later.")
    code = verify.new_code()
    try:
        verify.deliver(body.channel, address, code)
    except RuntimeError:
        raise HTTPException(503, "Could not send the code right now.")
    update_session(case["token"], otp=verify.make_challenge(body.channel, code), otp_sends=sends + 1)
    audit.log_event("survivor", "verify_started")
    result = {"sent": True, "expires_in": verify.CODE_TTL}
    if verify.show_demo_code():
        result["demo_code"] = code  # demo only
    return result


@router.post("/cases/me/verify/confirm", dependencies=[Depends(limit("otp_confirm", 20, 3600))])
def verify_confirm(body: VerifyConfirm, case=Depends(current_case)):
    challenge = case.get("otp")
    status, new_challenge = verify.check_code(challenge, body.code)
    if status == "ok":
        update_session(case["token"], otp=None, verified={"method": challenge["channel"]})
        audit.log_event("survivor", "verify_ok")
        return {"verified": True, "method": challenge["channel"]}
    update_session(case["token"], otp=new_challenge)
    audit.log_event("survivor", "verify_failed")
    if status == "locked":
        raise HTTPException(429, "Too many wrong codes. Please request a new code.")
    if status in ("expired", "none"):
        raise HTTPException(400, "Please request a new code.")
    raise HTTPException(400, "Incorrect code.")


@router.post("/cases/me/verify/fayda", dependencies=[Depends(limit("fayda", 10, 3600))])
def verify_fayda(body: FaydaIn, case=Depends(current_case)):
    """OPTIONAL. Off unless FAYDA_MODE is set. See fayda.py for what a real integration needs."""
    try:
        sub = fayda.exchange_code(body.code)
    except NotImplementedError:
        raise HTTPException(501, "Fayda verification is not enabled.")
    if sub is None:
        audit.log_event("survivor", "verify_failed")
        raise HTTPException(400, "Fayda verification failed.")
    update_session(case["token"], verified={"method": "fayda", "fayda_hash": fayda.link_hash(sub)})
    audit.log_event("survivor", "verify_ok")
    return {"verified": True, "method": "fayda"}


@router.post("/cases/me/request-contact")
def request_contact(body: ContactIn, case=Depends(current_case), conn=Depends(get_db)):
    if not body.consent:
        raise HTTPException(400, "Consent is required to share this case with the organization.")
    verified = case.get("verified")
    if not verified:
        raise HTTPException(403, "Please verify first (one-time code).")
    try:
        vault.share_with_organization(conn, case["case_id"], case["dek"], body.contact,
                                      verified["method"], verified.get("fayda_hash"))
    except ValueError:
        raise HTTPException(409, "An open request already exists for this verified person.")
    audit.log_event("survivor", "consent_given", case["case_id"])  # staff can now see this case
    return {"ok": True, "level": 2, "verified_via": verified["method"]}


@router.post("/cases/me/withdraw")
def withdraw(case=Depends(current_case), conn=Depends(get_db)):
    vault.withdraw_sharing(conn, case["case_id"])
    audit.log_event("survivor", "consent_withdrawn", case["case_id"])
    return {"ok": True, "level": 1}


# ---------- staff sign-in ----------
@router.post("/auth/login", dependencies=[Depends(limit("login", 10, 60))])
def staff_login(body: LoginIn, conn=Depends(get_db)):
    username = body.username.strip().lower()
    if lockout.is_locked(username):
        audit.log_event("anonymous", "login_blocked_lockout")
        raise HTTPException(429, "Too many attempts. Please try again later.")
    row = conn.execute("SELECT id, username, password_hash, role, is_active FROM users WHERE username=?",
                       (username,)).fetchone()
    ok = verify_secret_or_dummy(row["password_hash"] if row else None, body.password)
    if not row or not ok or not row["is_active"]:
        lockout.record_failure(username)
        audit.log_event("anonymous", "login_failed")
        raise HTTPException(401, "Invalid username or password.")
    lockout.clear(username)
    audit.log_event(row["username"], "login")
    return {"token": issue_staff_token(row["id"]), "role": row["role"], "expires_in": STAFF_TTL}


@router.post("/auth/logout")
def staff_logout(staff=Depends(require_role("case_officer", "admin"))):
    revoke(staff["jti"], staff["exp"])
    audit.log_event(staff["username"], "logout")
    return {"ok": True}


# ---------- case officer ----------
@router.get("/staff/queue")
def queue(staff=Depends(require_role("case_officer")), conn=Depends(get_db)):
    return vault.staff_queue(conn, staff["user_id"])  # IDs and status only, never content


@router.post("/staff/cases/{case_id}/claim")
def claim(case_id: str = CASE_ID, staff=Depends(require_role("case_officer")), conn=Depends(get_db)):
    if not vault.claim_case(conn, case_id, staff["user_id"]):
        raise HTTPException(409, "Case is not available to claim.")
    audit.log_event(staff["username"], "case_claimed", case_id)
    return {"ok": True}


@router.get("/staff/cases/{case_id}")
def open_case(case_id: str = CASE_ID, staff=Depends(require_role("case_officer")), conn=Depends(get_db)):
    try:
        result = vault.open_case_as_officer(conn, case_id, staff["user_id"])
    except (LookupError, PermissionError):
        # Same answer whether the case does not exist, is private (Level 1) or is someone
        # else's, so officers cannot probe for private records. No case ID is logged.
        audit.log_event(staff["username"], "case_open_denied")
        raise HTTPException(404, "Not found.")
    audit.log_event(staff["username"], "case_opened", case_id)  # logged on every read
    return result


# ---------- admin: accounts and audit log (no access to any case content) ----------
@router.post("/admin/users", status_code=201)
def create_user(body: NewUser, admin=Depends(require_role("admin")), conn=Depends(get_db)):
    try:
        conn.execute("INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
                     (body.username, hash_secret(body.password), body.role))
        conn.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username already exists.")
    audit.log_event(admin["username"], f"user_created:{body.username}")
    return {"ok": True}


@router.get("/admin/users")
def list_users(admin=Depends(require_role("admin")), conn=Depends(get_db)):
    rows = conn.execute("SELECT id, username, role, is_active, created_at FROM users ORDER BY id").fetchall()
    return [dict(r) for r in rows]


@router.post("/admin/users/{user_id}/deactivate")
def deactivate_user(user_id: int, admin=Depends(require_role("admin")), conn=Depends(get_db)):
    if user_id == admin["user_id"]:
        raise HTTPException(400, "You cannot deactivate your own account.")
    cur = conn.execute("UPDATE users SET is_active=0 WHERE id=?", (user_id,))
    conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, "Not found.")
    audit.log_event(admin["username"], f"user_deactivated:{user_id}")
    return {"ok": True}


@router.get("/audit/verify")
def verify_log(admin=Depends(require_role("admin"))):
    return audit.verify_chain()


@router.get("/audit/recent")
def recent_log(limit_n: int = 50, admin=Depends(require_role("admin")), conn=Depends(get_db)):
    rows = conn.execute("SELECT id, ts, actor, action, case_id FROM audit_log ORDER BY id DESC LIMIT ?",
                        (max(1, min(limit_n, 200)),)).fetchall()
    return [dict(r) for r in rows]
