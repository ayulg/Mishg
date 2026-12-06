# Mishig threat model: top 8 risks (security lead: Marta)

Prototype. All demo data is synthetic. No external security audit yet.
Status key: BUILT = in this code and tested | FRONTEND = Kenean's part | PROCESS = team habit | PLANNED = not built.

## 1. Someone near her checks her phone (partner, family, anyone with her phone or PIN)
- Could happen: history, saved login, lock-screen previews, a code written on paper.
- BUILT: no cookies, `Cache-Control: no-store` on every response, case session lives 30 minutes in server memory and ends on logout or delete, the access code is never stored in readable form, "erase everything" endpoint.
- FRONTEND: quick-exit button, keep the token in memory only (never saved browser storage), neutral screens, no notifications.
- Residual: stalkerware or a shared cloud login on her phone is outside our control; a paper code can be found.

## 2. Staff misuse (an officer or admin snooping)
- Could happen: browsing private cases, reading more than needed, quietly creating accounts.
- BUILT: private (Level 1) records are encrypted with a key made from her access code, so NO staff role can read them. Officers open only cases assigned to them AND shared with consent. Admins can manage accounts and read the audit log but can never read case content. Every open is logged in a tamper-evident chain. Withdrawing consent removes access at once. Probing for private case IDs returns the same "not found" as a missing case. The audit log never records private case IDs.
- Residual: an assigned officer can copy what she shared; an admin can create a rogue officer account (two-person approval PLANNED); deleting the newest audit rows cannot be detected unless `latest_hash` is kept outside the database.

## 3. Data leak (stolen database, backup or server)
- BUILT: AES-256-GCM for reports, evidence files and retaliation notes; contact details under a separate key; passwords and access codes hashed with Argon2id; logs hold events only, no content or contact details; erasing a case also makes any leftover file unreadable.
- Residual: for shared (Level 2) cases an attacker who steals BOTH the database and MASTER_KEY can read them; the server sees plaintext while handling a request (browser-side end-to-end encryption PLANNED); metadata such as times and levels is visible. Real deployment must be hosted in Ethiopia (Proclamation 1321/2024) with HTTPS and backups.

## 4. Account takeover (staff passwords, survivor access codes)
- BUILT: staff passwords at least 12 characters and hashed with Argon2id; 5 failed attempts lock the username for 15 minutes, applied equally to real and fake usernames; per-IP rate limits; staff tokens are signed JWTs that expire in 30 minutes, are revoked on logout, and are re-checked against the database on every request (deactivation and role changes act at once; the role is never read from the token); generic error messages; equal work for unknown users to hide timing differences. Survivor access codes have about 80 bits of randomness.
- PLANNED: authenticator-app MFA for staff.
- Residual: an attacker can deliberately lock a known username for 15 minutes; IP limits are weak behind shared networks; a lost access code cannot be recovered (by design).

## 5. Fake or flooding requests (wasting staff time, hiding real cases)
- BUILT: sharing with the organization (Level 2) needs a one-time code (6 digits, 10 minutes, 5 wrong tries, 3 sends per session, per-IP limits); the code is stored only as a keyed fingerprint and the phone/email is not kept; optional Fayda route limits one open request per verified person without storing her Fayda number; rate limits on creating cases, uploads and logins; evidence count and size limits.
- Design rule: triage sorts by URGENCY only, never credibility (Nejat). The platform never labels anyone fake. Verification is about reducing mass abuse, never about doubting her story.
- PLANNED: a real SMS/email provider (the prototype prints codes to the server console), and a production Fayda agreement.
- Residual: determined flooding from many numbers or addresses; anyone holding her phone can read her code (it is a risk of the channel, so the interface should suggest a safe number or a new email); SMS sending costs money, so limits matter.

## 6. Malicious uploads
- BUILT: only PNG, JPEG, PDF and plain text, decided from the file's first bytes (the client's claim is ignored); 10 MB and 10-file limits, with oversized requests refused early; random stored names; files encrypted on disk, never executed and never served back.
- Residual: no malware scanning; anyone who later opens a PDF should do so in a safe environment.

## 7. AI assistant leaks or is tricked (prompt injection)
- Rule for Ayantu's code: the chatbot never imports `vault` or reads the database; it answers only from the vetted knowledge folder; access is enforced in code, not in the prompt; danger words show helplines first; no chat is stored by default; hosted AI APIs are used in the demo with synthetic data only.
- Residual: replies may be weaker in Afaan Oromo and Amharic, so native-speaker review is needed; real deployment needs a self-hosted or on-device model.

## 8. Secrets and team mistakes
- BUILT: three separate secrets (MASTER_KEY, IDENTITY_KEY, JWT_SECRET) kept in a `.env` file that Git ignores; the app refuses to start if a key is missing or reused; tests use temporary keys; seed data is synthetic with random passwords.
- PROCESS: MFA on GitHub and email; never paste keys or `.env` into chat or screenshots; no real survivor data anywhere (development, demo or AI prompts); if a key leaks, generate new ones and re-run the seed script.
- Residual: human error, which no code removes.

## Honest limits to say out loud
Server-side encryption (not end-to-end yet) · in-memory sessions and limits, one server process · no MFA yet · no external audit · server timestamps on evidence are signed receipts, not legally certified timestamps.
