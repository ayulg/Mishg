"""All cryptography lives here, built only on vetted libraries (never custom crypto).

- AES-256-GCM: authenticated encryption. Any change to the ciphertext, the key, or the
  "associated data" makes decryption fail instead of returning garbage.
- Associated data (AAD) binds each ciphertext to its case, so a ciphertext copied from
  one case into another will not decrypt.
- Argon2id turns the survivor's access code into a key (slow on purpose).
"""
import hashlib
import hmac
import os

from argon2.low_level import Type, hash_secret_raw
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def new_key() -> bytes:
    return AESGCM.generate_key(bit_length=256)


def encrypt(key: bytes, plaintext: bytes, aad: bytes) -> tuple[bytes, bytes]:
    nonce = os.urandom(12)  # fresh random nonce for every encryption
    return nonce, AESGCM(key).encrypt(nonce, plaintext, aad)


def decrypt(key: bytes, nonce: bytes, ciphertext: bytes, aad: bytes) -> bytes:
    # Raises cryptography.exceptions.InvalidTag on a wrong key, wrong AAD or tampering.
    return AESGCM(key).decrypt(nonce, ciphertext, aad)


def derive_kek(secret: str, salt: bytes) -> bytes:
    """Key-encryption key derived from the survivor's access code."""
    return hash_secret_raw(
        secret.encode(), salt, time_cost=3, memory_cost=65536,
        parallelism=2, hash_len=32, type=Type.ID,
    )


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def receipt_signature(master_key: bytes, sha256: str, size: int, timestamp: str) -> str:
    """Server-signed receipt: 'this file hash + size existed at this server time'.
    The signature (HMAC-SHA256 with a key derived from MASTER_KEY) proves the receipt was
    issued by us and not edited. It is a server timestamp, NOT a legally certified one."""
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
               info=b"mishig-evidence-receipt").derive(master_key)
    return hmac.new(key, f"{sha256}|{size}|{timestamp}".encode(), hashlib.sha256).hexdigest()


def derive_subkey(key: bytes, info: bytes) -> bytes:
    """Independent key for one purpose, derived from a main key (so one secret can serve
    several jobs without the jobs sharing a key)."""
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(key)


def keyed_hash(key: bytes, info: bytes, value: str) -> str:
    """One-way, keyed fingerprint of a value. Cannot be reversed or guessed without the key."""
    return hmac.new(derive_subkey(key, info), value.encode(), hashlib.sha256).hexdigest()
