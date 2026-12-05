# security/ : Mishig secure core (Marta)

Prototype. All demo data is synthetic. Not independently audited.
See THREAT_MODEL.md (top 8 risks) and DEMO_CHECKLIST.md.

## Integration

This package is mounted by the single backend application at `app.main:app`. Do not start a second security server. Configuration is read from the backend-root `.env`.

## Run tests (from backend root)
    python -m venv .venv
    .venv\Scripts\activate                 # Windows   (macOS/Linux: source .venv/bin/activate)
    pip install -r requirements.txt
    python -m security.scripts.gen_keys  # prints secret lines; put them in the backend-root .env
    python -m security.scripts.seed_demo  # synthetic staff + 1 case (passwords shown once)
    uvicorn app.main:app --no-access-log --workers 1
    python -m pytest -q

## Who can do what (RBAC)
| Caller | How they sign in | Can | Cannot |
|---|---|---|---|
| Survivor | case ID + access code -> opaque token (30 min) | read/add to her own case, share, withdraw, erase | see any other case |
| case_officer | username + password -> JWT (30 min) | queue of SHARED cases, claim, open cases assigned to them | read private (Level 1) cases, unassigned cases, admin functions |
| admin | username + password -> JWT (30 min) | create/deactivate staff, read and verify audit log | read ANY case content, claim cases |

Send tokens as header:  `Authorization: Bearer <token>`.  Roles are read from the database on every request, never from the token.

## Endpoints (reference; Hasu may move them)
| Who | Endpoint | What |
|---|---|---|
| anyone | POST /api/cases | Level 1 private record -> case_id + access_code (shown once) + token |
| anyone | POST /api/cases/access | log in again with case_id + access_code |
| case token | GET /api/cases/me | read own report |
| case token | DELETE /api/cases/me | erase everything (report, evidence, notes, contact) |
| case token | POST/GET /api/cases/me/retaliation | encrypted retaliation log |
| case token | POST/GET /api/cases/me/evidence, GET .../evidence/{id}/verify | encrypted evidence, SHA-256, signed receipt, integrity check |
| case token | POST /api/cases/me/verify/start, POST .../verify/confirm | one-time code to a phone or email to limit automated repeated requests |
| case token | POST /api/cases/me/verify/fayda | OPTIONAL Fayda route (off by default; stub, see fayda.py) |
| case token | POST /api/cases/me/request-contact | Level 2: consent + contact details (needs verification first) |
| case token | POST /api/cases/me/withdraw | withdraw consent (officer loses access, contact deleted) |
| anyone | POST /api/auth/login | staff login (lockout after 5 failures) |
| staff | POST /api/auth/logout | revokes the token |
| case_officer | GET /api/staff/queue, POST .../claim, GET /api/staff/cases/{id} | shared cases only |
| admin | POST /api/admin/users, GET /api/admin/users, POST .../deactivate | staff accounts (password at least 12 characters) |
| admin | GET /api/audit/verify, GET /api/audit/recent | check the log chain, list events |

## Files
- crypto.py      AES-256-GCM, Argon2id key derivation, SHA-256, evidence receipts
- passwords.py   password/code hashing, case ID + access code generation
- vault.py       all secure storage logic (call these from backend routes)
- auth.py        sign-in checks and role-based access control
- tokens.py      staff JWTs (HS256 only, 30 min, revocation)
- audit.py       hash-chained audit log + verify
- sessions.py    in-memory survivor sessions (case keys never written to disk)
- ratelimit.py   per-IP rate limits and per-account lockout
- verify.py      one-time codes for Level 2 (demo sender; real SMS/email provider is planned)
- fayda.py       optional Fayda slot (stub, off by default; no invented endpoints)
- routes.py      reference endpoints

## Backend-root keys

Run `python -m security.scripts.gen_keys` from the backend root and place the generated `MASTER_KEY`, `IDENTITY_KEY`, `JWT_SECRET`, and `CONTACT_KEY` lines in the backend-root `.env`. Never commit or share the generated values.

## Level 2 verification (how it works)
1. She asks for a code for a phone or email she chooses (it can be a friend's, or a new address).
2. A 6-digit code, valid 10 minutes, 5 wrong tries, 3 sends per session. Only a keyed fingerprint is kept, in server memory.
3. The phone/email is NOT stored afterwards. Staff only learn HOW she was verified (phone, email or fayda), never the number or address used.
4. Optional Fayda: asks for no personal fields; only a keyed fingerprint of the pseudonymous token is kept, to allow one open request per person. The Fayda number is never stored. Real use needs a relying-party agreement with the National ID Program; the demo uses the mock (FAYDA_MODE=mock).
5. Real messages must be neutral and must not identify the app or the reason for contact.
In demo mode codes are not logged. DEMO_SHOW_OTP=1 returns a code in the response for synthetic demos only.

## Known limits (say these honestly in the pitch)
- Server-side encryption: the server sees plaintext while handling a request. Browser-side end-to-end encryption is the production plan.
- A lost access code means the Level 1 record cannot be recovered. By design.
- Sessions, revocations, rate limits and lockouts are in memory (single process). Use Redis in production.
- No real SMS/email provider yet (demo sender only), and the Fayda route is a stub.
- No MFA yet. Lockout can be used to lock a known username for 15 minutes.
- The audit chain cannot detect deletion of the newest rows. Anchor `latest_hash` outside the database.
- Evidence receipts are server-signed timestamps, not legally certified timestamps.
- No external security audit yet.
