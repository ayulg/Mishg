"""OPTIONAL "Verify with Fayda" slot. Off by default. This file is a clearly labelled STUB:
no real Fayda endpoint, credential or key is invented here.

What a real integration must do (Fayda eSignet, OpenID Connect):
  1. Get relying-party credentials from the National ID Program (agreement + client ID + key).
     Use their SANDBOX for demos.
  2. Ask for NO personal fields (empty claims = a yes/no check). We never need her name,
     phone, photo, or her 12-digit Fayda number.
  3. Exchange the login `code` on the SERVER and read the pseudonymous subject (`sub`).
     NEVER accept a `sub` from the browser: anyone could forge it.
  4. Keep only link_hash(sub). Never store the Fayda number.
  5. Use it only for the purpose she consented to (the law limits other uses).

FAYDA_MODE=off   (default) -> route answers 501
FAYDA_MODE=mock  -> codes that look like SANDBOX-xyz count as a synthetic person (demo/tests)
"""
import os

from .config import get_settings
from .crypto import keyed_hash


def mode() -> str:
    return os.environ.get("FAYDA_MODE", "off")


def exchange_code(code: str):
    """Returns the pseudonymous subject for a valid login, None if invalid.
    Raises NotImplementedError when Fayda verification is not enabled."""
    if mode() == "mock":
        if code.startswith("SANDBOX-") and 8 < len(code) <= 64:
            return "synthetic-sub-" + code[8:]
        return None
    raise NotImplementedError("Fayda verification is not enabled.")


def link_hash(sub: str) -> str:
    return keyed_hash(get_settings().identity_key, b"mishig-fayda-link", sub)
