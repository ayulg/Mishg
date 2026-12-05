"""Staff login tokens (JWT, HS256).

- Short life (30 minutes). Signed with JWT_SECRET. Only HS256 is accepted, so a forged
  token with "alg: none" is rejected.
- The token holds only the user id and a unique id (jti). The ROLE is read from the
  database on every request, so deactivating an account or changing a role takes effect
  immediately, and a stolen token can never carry a role the user does not have.
- Logout adds the token's jti to a revocation list (in memory; use Redis in production).

Survivors do NOT use JWTs: their session holds the case encryption key in server memory
only, so it cannot be put inside a token the browser keeps."""
import secrets
import threading
import time

import jwt

from .config import get_settings

ISSUER = "mishig"
STAFF_TTL = 1800  # seconds

_revoked: dict = {}  # jti -> expiry time
_lock = threading.Lock()


def issue_staff_token(user_id: int, ttl: int = STAFF_TTL) -> str:
    now = int(time.time())
    payload = {"iss": ISSUER, "sub": str(user_id), "jti": secrets.token_hex(16),
               "iat": now, "exp": now + ttl}
    return jwt.encode(payload, get_settings().jwt_secret, algorithm="HS256")


def decode_staff_token(token: str):
    """Returns the payload, or None if the token is invalid, expired or revoked."""
    try:
        payload = jwt.decode(
            token, get_settings().jwt_secret, algorithms=["HS256"], issuer=ISSUER,
            options={"require": ["exp", "iat", "sub", "jti"]},
        )
    except jwt.PyJWTError:
        return None
    with _lock:
        if payload["jti"] in _revoked:
            return None
    return payload


def revoke(jti: str, exp: int) -> None:
    now = time.time()
    with _lock:
        for k in [k for k, v in _revoked.items() if v < now]:
            del _revoked[k]
        _revoked[jti] = exp


def clear_revoked() -> None:
    with _lock:
        _revoked.clear()
