"""Level 2 verification by one-time code (phone or email).

Purpose: make mass fake requests costly, NOT to prove her story or who she is.
- The code is 6 digits, valid 10 minutes, 5 wrong tries, at most 3 sends per session.
- Only a keyed fingerprint of the code is kept, in server memory, inside her session.
- The phone number or email is NOT stored after sending. (Her contact for staff is a
  separate choice she makes when she consents.)
- Messages must be neutral ("Your code is 123456"): no app name, no GBV words.

DEMO MODE (OTP_MODE=demo, the default) prints the code to the server console instead of
sending anything. Setting DEMO_SHOW_OTP=1 also returns it in the API response so a demo
needs no phone. NEVER enable that outside a synthetic-data demo. A real launch must plug
an SMS/email provider into deliver()."""
import hmac
import os
import re
import secrets
import time

from .config import get_settings
from .crypto import keyed_hash

CODE_TTL = 600
MAX_ATTEMPTS = 5
MAX_SENDS = 3

_PHONE = re.compile(r"^\+?\d{9,15}$")
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,120}\.[^@\s]{2,}$")


def normalize_address(channel: str, address: str) -> str:
    a = address.strip()
    if channel == "phone":
        a = re.sub(r"[\s\-().]", "", a)
        if not _PHONE.match(a):
            raise ValueError("Enter a valid phone number.")
    else:
        a = a.lower()
        if not _EMAIL.match(a):
            raise ValueError("Enter a valid email address.")
    return a


def new_code() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def _hash_code(code: str) -> str:
    return keyed_hash(get_settings().master_key, b"mishig-otp", code)


def make_challenge(channel: str, code: str) -> dict:
    return {"channel": channel, "code_hash": _hash_code(code),
            "expires": time.time() + CODE_TTL, "attempts": 0}


def check_code(challenge, code: str):
    """Returns (status, new_challenge). status: ok | bad | expired | locked | none."""
    if not challenge:
        return "none", None
    if time.time() > challenge["expires"]:
        return "expired", None
    if challenge["attempts"] >= MAX_ATTEMPTS:
        return "locked", None
    if hmac.compare_digest(_hash_code(code.strip()), challenge["code_hash"]):
        return "ok", None
    attempts = challenge["attempts"] + 1
    if attempts >= MAX_ATTEMPTS:
        return "locked", None
    return "bad", {**challenge, "attempts": attempts}


def _mask(channel: str, address: str) -> str:
    return "***" + address[-3:] if channel == "phone" else address[:1] + "***@" + address.split("@")[-1]


def deliver(channel: str, address: str, code: str) -> None:
    if os.environ.get("OTP_MODE", "demo") != "demo":
        raise RuntimeError("No SMS or email provider is configured.")
    print(f"[DEMO OTP, synthetic only] to {channel} {_mask(channel, address)}: code {code}", flush=True)


def show_demo_code() -> bool:
    return os.environ.get("OTP_MODE", "demo") == "demo" and os.environ.get("DEMO_SHOW_OTP") == "1"
