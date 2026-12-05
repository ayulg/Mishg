import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import config, db

def _production_key() -> bytes:
    secret = config.get("CONTACT_KEY")
    if not secret:
        raise RuntimeError("CONTACT_KEY must be set in production")
    try:
        decoded = base64.b64decode(secret.encode("ascii"), altchars=b"-_", validate=True)
    except (ValueError, UnicodeEncodeError):
        raise RuntimeError("CONTACT_KEY must be base64-encoded 32-byte key") from None
    if len(decoded) != 32:
        raise RuntimeError("CONTACT_KEY must be base64-encoded 32-byte key")
    return decoded

def validate_key():
    if not config.demo():
        _production_key()

def _key() -> bytes:
    secret = config.get("CONTACT_KEY")
    if not secret:
        raise RuntimeError("CONTACT_KEY not set")
    if not config.demo():
        return _production_key()
    try:
        decoded = base64.b64decode(secret.encode("ascii"), altchars=b"-_", validate=True)
    except Exception:
        decoded = b""
    return decoded if len(decoded) == 32 else hashlib.sha256(secret.encode()).digest()

def encrypt_contact(ticket: str, contact: str) -> bytes:
    nonce = os.urandom(12)
    ciphertext = AESGCM(_key()).encrypt(nonce, contact.encode(), ticket.encode())
    return nonce + ciphertext

def decrypt_contact(ticket: str, contact_enc: bytes) -> str:
    value = bytes(contact_enc)
    return AESGCM(_key()).decrypt(value[:12], value[12:], ticket.encode()).decode()

def get_contact(ticket: str) -> str | None:
    row = db.run("SELECT contact_enc FROM l2_contacts WHERE ticket=?", (ticket,), one=True)
    return decrypt_contact(ticket, row["contact_enc"]) if row else None