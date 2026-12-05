"""Who is calling? (authentication) and are they allowed? (role-based access control)

Three kinds of caller:
  survivor       -> opaque case token (session holds her case key in server memory)
  case_officer   -> staff JWT; may open ONLY cases assigned to them and shared with consent
  admin          -> staff JWT; manages staff accounts and the audit log; can NOT read any case

Deny by default: every protected route must declare a dependency from this file.
A test walks every route and fails if an unprotected one appears."""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .audit import log_event
from .db import get_db
from .sessions import get_session
from .tokens import decode_staff_token

STAFF_ROLES = ("case_officer", "admin")

# Declares the bearer scheme so the /docs page shows an "Authorize" button.
_bearer = HTTPBearer(auto_error=False)


def _token(creds) -> str:
    if creds is None or not creds.credentials:
        raise HTTPException(401, "Not authenticated.")
    return creds.credentials.strip()


def current_staff(creds: HTTPAuthorizationCredentials = Depends(_bearer), conn=Depends(get_db)) -> dict:
    token = _token(creds)
    payload = decode_staff_token(token)
    if payload is None:
        raise HTTPException(401, "Not authenticated.")
    row = conn.execute("SELECT id, username, role, is_active FROM users WHERE id=?",
                       (int(payload["sub"]),)).fetchone()
    if row is None or not row["is_active"]:
        raise HTTPException(401, "Not authenticated.")
    # The role comes from the database, never from the token.
    return {"user_id": row["id"], "username": row["username"], "role": row["role"],
            "jti": payload["jti"], "exp": payload["exp"]}


def require_role(*roles: str):
    def dependency(staff: dict = Depends(current_staff)) -> dict:
        if staff["role"] not in roles:
            log_event(staff["username"], "access_denied")
            raise HTTPException(403, "You do not have permission for this action.")
        return staff
    return dependency


def current_case(creds: HTTPAuthorizationCredentials = Depends(_bearer)) -> dict:
    token = _token(creds)
    sess = get_session(token)
    if not sess or sess.get("kind") != "case":
        raise HTTPException(401, "Not authenticated.")
    return {**sess, "token": token}
