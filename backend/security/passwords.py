import re
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_ph = PasswordHasher()  # Argon2id with safe defaults
# No I, O, 0 or 1, so codes are easy to read aloud or copy by hand.
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_DUMMY_HASH = _ph.hash("timing-equaliser")


def hash_secret(value: str) -> str:
    return _ph.hash(value)


def verify_secret(stored_hash: str, value: str) -> bool:
    try:
        return _ph.verify(stored_hash, value)
    except (VerifyMismatchError, InvalidHashError):
        return False


def verify_secret_or_dummy(stored_hash, value: str) -> bool:
    """If the account/case does not exist, still do the same amount of work, so
    response time does not reveal whether an ID exists."""
    if stored_hash is None:
        verify_secret(_DUMMY_HASH, value)
        return False
    return verify_secret(stored_hash, value)


def _group(n: int) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(n))


def new_case_id() -> str:
    return f"MG-{_group(4)}-{_group(4)}"


def new_access_code() -> str:
    """16 random characters = about 80 bits of entropy. Returned without dashes."""
    return _group(16)


def format_code(code: str) -> str:
    return "-".join(code[i:i + 4] for i in range(0, len(code), 4))


def normalize_code(code: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", code.upper())
