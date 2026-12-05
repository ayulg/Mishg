# Demo checklist (security part)

## Day before / one hour before
- [ ] `python -m pytest security/tests -q` shows all tests passed
- [ ] Backend-root `.env` has unique MASTER_KEY, IDENTITY_KEY, JWT_SECRET and CONTACT_KEY values; never share or screenshot them
- [ ] `git status` does not list `.env`, any `.db` file or `.venv`
- [ ] Start from a fresh synthetic database, then run `python -m security.scripts.seed_demo`; no L1 access code is printed
- [ ] Start the single app with `uvicorn app.main:app --workers 1 --no-access-log`
- [ ] `.env` has `OTP_MODE=demo`; `DEMO_SHOW_OTP` and `FAYDA_MODE` only if you want the no-phone or sandbox demo (synthetic only)
- [ ] Every screen and record shows SYNTHETIC; no real names, numbers or stories anywhere, including in AI prompts
- [ ] Frontend: quick exit works, token kept in memory only
- [ ] Screen sharing: close password notes, terminals showing keys, and personal tabs
- [ ] Backup plan: a 2-minute screen recording of the full flow

## Two-minute security demo (say the point, then show it)
1. **Private record.** Create a synthetic case. "Shown once: her access code. We store only a hash." (Show the long unreadable `content_ct` value in the database, not the story.)
2. **Staff cannot see it.** Log in as officer1: the queue is empty, opening her case ID returns "not found". "Not even a case officer or admin can read a private record."
3. **Verify, then consent.** She asks for a one-time code (in demo mode it is returned only when configured and is never logged). "Verification limits repeated requests; it never questions her story, and the verification address is not stored by the verifier." Then she chooses to share contact details. Now officer1 sees it in the queue, claims it and opens it. "She decided, and only the assigned officer can read it."
4. **Accountability.** Log in as admin1: audit log shows who opened what; the verify call says the chain is intact. Admin tries to open the case: refused. "Admins manage accounts, never case content."
5. **Control.** She withdraws consent: officer1 loses access immediately. Then she erases the case entirely.
6. **Evidence.** Upload a synthetic image: show its SHA-256 and signed receipt; "verify" says intact.

## Questions judges may ask (short answers)
- *Why not require Fayda?* Only about a third of people are enrolled so far, and a government-linked login can keep survivors away. We offer it as an option and never store the Fayda number.
- *Doesn't a code stop real survivors too?* It is one short code to a number she picks (a friend's, if she wants). Level 1 needs no verification at all.
- *Is it end-to-end encrypted?* Not yet. Private records are unreadable to staff and database thieves; the server sees plaintext while handling a request. Browser-side encryption is the next phase.
- *What if she loses her code?* The private record cannot be recovered. That is the price of staff never being able to read it; the interface warns her first.
- *What if a key leaks?* Generate new keys, re-encrypt shared cases, and tell affected survivors. Private records are protected by her code, not the server key.
- *Who guards the guards?* Hash-chained audit log, least-privilege roles, accounts disabled instantly; two-person approval for new staff is planned.
- *Is the data really synthetic?* Yes, by rule, and every record is labelled SYNTHETIC.
