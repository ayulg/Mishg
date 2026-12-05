"""Generate independent 256-bit secrets and print them as .env lines.

MASTER_KEY   -> lets the organization open cases a survivor chose to share (Level 2+);
                also signs evidence receipts
IDENTITY_KEY -> encrypts survivor contact details (separate, so one leaked key does not
                reveal both the story and the identity)
JWT_SECRET   -> signs staff login tokens
CONTACT_KEY  -> encrypts Hasu's L2 contact store
"""
import base64
import secrets


def new_key() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()


if __name__ == "__main__":
    print(f"MASTER_KEY={new_key()}")
    print(f"IDENTITY_KEY={new_key()}")
    print(f"JWT_SECRET={new_key()}")
    print(f"CONTACT_KEY={new_key()}")
