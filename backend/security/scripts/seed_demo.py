"""Create SYNTHETIC demo data: three staff accounts and one fictional Level 1 case.
Run from the repo root:  python -m security.scripts.seed_demo
Passwords are random each run and printed once. Never use real names or real stories."""
import secrets

from ..config import get_settings
from ..db import get_connection, init_db
from ..passwords import hash_secret
from ..vault import create_case

STAFF = [("officer1", "case_officer"), ("officer2", "case_officer"), ("admin1", "admin")]


def main() -> None:
    get_settings()
    init_db()
    conn = get_connection()
    try:
        print("Synthetic demo accounts (shown once):")
        for username, role in STAFF:
            if conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                print(f"  {username:12} already exists (password unchanged)")
                continue
            pw = secrets.token_urlsafe(14)
            conn.execute("INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
                         (username, hash_secret(pw), role))
            print(f"  {username:12} role={role:12} password={pw}")
        conn.commit()
        case_id, code, _ = create_case(conn, "SYNTHETIC DEMO CASE: fictional report written for the hackathon demo.")
        print(f"\nSynthetic Level 1 case:  {case_id}   access code: {code}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
