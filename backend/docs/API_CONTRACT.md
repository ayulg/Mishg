# Mishig API Contract

Base URL in local development: `http://127.0.0.1:8000`. All responses include `Cache-Control: no-store`. Staff requests use `Authorization: Bearer <JWT>`; survivor case requests use `Authorization: Bearer <case-token>`. Access codes and tokens belong in request bodies or headers, never URLs.

## Hasu Compatibility Routes

| Method and URL | Request | Authentication | Response | Common errors |
|---|---|---|---|---|
| `POST /l1/record` | `multipart/form-data`: `text` (optional if evidence supplied), `lang` (`am`, `en`, `om`), `files` (optional files) | Anonymous | `{case_id, access_code, token, lang, receipts, warning}`. The code is shown once. Evidence uses Marta's content sniffing, encryption, and signed receipt implementation. | `400` invalid/empty input; `413` too large; `415` unsupported evidence |
| `POST /l1/open` | JSON: `{case_id, access_code}` | Anonymous credentials in body | `{case_id, token, text}` | `401` wrong or unknown credentials |
| `POST /l1/verify` | JSON: `{case_id, access_code}` | Anonymous credentials in body | `{verified: true}` | `401` wrong or unknown credentials |
| `POST /l1/append` | JSON: `{kind, text?, files?}`; evidence file values are base64 strings | Survivor case bearer token | `{ok: true}` or `{ok: true, receipts}` | `400` missing/invalid input; `401` no valid case token; `413` too large; `415` unsupported evidence |
| `POST /l1/delete` | No body | Survivor case bearer token | `{ok: true}` | `401` no valid case token |
| `POST /l2/verify/start` | JSON: `{contact}` | No account; phone chosen by survivor | `{sent: true, verification_token, demo_code?}` | `422` invalid phone input; `429` rate limit; `503` sender unavailable |
| `POST /l2/verify/confirm` | JSON: `{contact, code, verification_token}` | Verification token from start, in body | `{token}`; use this token with `/l2/request` | `400` incorrect/expired code; `429` rate limit |
| `POST /l2/request` | JSON: `{contact, lang?, consent, needs, age_band?, answers?, token?}`. `age_band`: `under18` or `18plus`; `needs`: counselling, case officer, or referral | Phone verification token unless `VERIFICATION_MODE=off`; consent required | `{ticket, message, message_status}` | `400` consent/answers invalid; `401` verification required; `409` duplicate open request; `429` limit/cooldown |
| `GET /l2/status/{ticket}` | Ticket in path | Ticket | `{status, referrals}` | `404` unknown ticket; `429` rate limit |
| `GET /directory` | Optional query: `type`, `region` | Public | Service rows from `data/services.csv`; unverified phone values are `UNVERIFIED` | Empty list if source file is absent |
| `GET /fixed-text` | None | Public | Contents of `shared/fixed_text.json` | Empty object if source file is absent |
| `POST /chat` | JSON: `{message, lang?}`; language is `am`, `en`, or `om` | Public | Assistant response; only message and language are forwarded | `422` invalid request; safe unavailable response if Ayantu's module is absent |
| `POST /ussd` | Form: `phoneNumber`, `text`, optional gateway `sessionId`, `serviceCode` | Gateway integration; provider allowlisting is deployment work | Plain-text `CON` or `END` screen, limited to 182 characters; danger flow shows emergency text, asks consent, then submits an urgent request | Invalid choice, request restriction, or unavailable service text |
| `GET /staff/l2/queue` | None | `case_officer` JWT | L2 request summaries sorted by urgency; no L1 content or contact | `401` unauthenticated; `403` wrong role |
| `POST /staff/l2/{ticket}/status` | JSON: `{status}` (`new`, `in_progress`, `closed`) | `case_officer` JWT | `{ok: true}` | `404` unknown ticket; `422` invalid status |
| `GET /staff/l2/{ticket}/contact` | Ticket in path | `case_officer` JWT | `{contact}`; audited | `401`, `403`, or `404` |
| `POST /staff/referrals` | JSON: `{ticket, service_id}` | `case_officer` JWT | `{ok: true}`; starts as `sent` | `404` unknown ticket/service; `401`/`403` |
| `POST /staff/referrals/{referral_id}/status` | JSON: `{status}` (`accepted`, `completed`, `declined`) | `case_officer` JWT | `{ok: true, status}` | `404` unknown referral; `409` invalid transition |
| `GET /stats` | None | `admin` JWT | Aggregate counts by tier, channel, week, referral status; counts below five are `"<5"` | `401` unauthenticated; `403` wrong role |
| `GET /staff/audit` | None | `admin` JWT | Marta's chained audit rows | `401` unauthenticated; `403` wrong role |
| `GET /health` | None | Public | `{ok: true}` | None |

## Marta Case and Security Routes

All paths below are under `/api`. The access code is used to establish a survivor case session; subsequent `/cases/me` operations use its bearer token. Staff use JWTs issued by `/auth/login`. Roles come from the database: `case_officer` or `admin`.

| Method and URL | Request | Authentication | Response | Common errors |
|---|---|---|---|---|
| `POST /api/cases` | JSON: `{report}` | Anonymous | `{case_id, access_code, token, warning}` | `422` invalid report; `429` rate limit |
| `POST /api/cases/access` | JSON: `{case_id, access_code}` | Anonymous credentials in body | `{token}` | `401` wrong or unknown credentials |
| `GET /api/cases/me` | None | Survivor case bearer token | Case summary, `report`, and `verified_via` | `401` invalid/expired session |
| `POST /api/cases/me/logout` | None | Survivor case bearer token | `{ok: true}` | `401` invalid/expired session |
| `DELETE /api/cases/me` | None | Survivor case bearer token | `{ok: true}`; erases the case and evidence | `401` invalid/expired session |
| `POST /api/cases/me/retaliation` | JSON: `{note, occurred_on?}` | Survivor case bearer token | `{ok: true}` | `401`, `422` |
| `GET /api/cases/me/retaliation` | None | Survivor case bearer token | Decrypted retaliation entries for this case | `401` |
| `POST /api/cases/me/evidence` | Multipart: `file` | Survivor case bearer token | Evidence ID, SHA-256, size, MIME, timestamp, signed receipt | `401`, `409` evidence limit, `413`, `415` |
| `GET /api/cases/me/evidence` | None | Survivor case bearer token | Evidence metadata and receipts | `401` |
| `GET /api/cases/me/evidence/{evidence_id}/verify` | Evidence ID in path | Survivor case bearer token | `{id, verified, sha256?, reason?}` | `401`, `404` |
| `POST /api/cases/me/verify/start` | JSON: `{channel, address}`; channel `phone` or `email` | Survivor case bearer token | `{sent, expires_in, demo_code?}` | `401`, `422`, `429`, `503` |
| `POST /api/cases/me/verify/confirm` | JSON: `{code}` | Survivor case bearer token | `{verified: true, method}` | `400` wrong/expired code; `401`; `429` |
| `POST /api/cases/me/verify/fayda` | JSON: `{code}` | Survivor case bearer token | Verification result when explicitly enabled | `401`, `501` when off |
| `POST /api/cases/me/request-contact` | JSON: `{contact, consent}` | Survivor case bearer token; one-time verification required | `{ok: true, level: 2, verified_via}` | `400` no consent; `403` unverified; `409` duplicate verified person |
| `POST /api/cases/me/withdraw` | None | Survivor case bearer token | `{ok: true, level: 1}`; removes shared contact and officer key access | `401` |
| `POST /api/auth/login` | JSON: `{username, password}` | Public credentials in body | `{token, role, expires_in}` | `401` invalid credentials; `429` lockout/rate limit |
| `POST /api/auth/logout` | None | Staff bearer JWT | `{ok: true}`; revokes token | `401`, `403` |
| `GET /api/staff/queue` | None | `case_officer` JWT | Shared case IDs/status only; never L1 content | `401`, `403` |
| `POST /api/staff/cases/{case_id}/claim` | Case ID in path | `case_officer` JWT | `{ok: true}` | `401`, `403`, `409` unavailable case |
| `GET /api/staff/cases/{case_id}` | Case ID in path | Assigned `case_officer` JWT; survivor consent required | Shared report, contact, retaliation and evidence metadata | `401`, `403`, `404` private/unassigned/unknown case |
| `POST /api/admin/users` | JSON: `{username, password, role}` | `admin` JWT | `201 {ok: true}` | `401`, `403`, `409` duplicate username, `422` password/role invalid |
| `GET /api/admin/users` | None | `admin` JWT | Staff account summaries; no password hashes | `401`, `403` |
| `POST /api/admin/users/{user_id}/deactivate` | User ID in path | `admin` JWT | `{ok: true}` | `400` self-deactivation; `401`, `403`, `404` |
| `GET /api/audit/verify` | None | `admin` JWT | `{ok, entries, first_bad_id, latest_hash}` | `401`, `403` |
| `GET /api/audit/recent` | Optional query: `limit_n` | `admin` JWT | Recent audit metadata only; no case content | `401`, `403` |

## Security and Deployment Notes

- Staff permissions are `case_officer` and `admin`; admins cannot open case content. L1 cases remain private unless the survivor verifies and consents to sharing.
- `/l1/open` now requires both `case_id` and `access_code` in JSON. `/l1/delete` requires the survivor bearer token. The native `/api/cases/access` and `DELETE /api/cases/me` routes are the canonical Marta endpoints.
- Use only the backend-root `.env`. `MASTER_KEY`, `IDENTITY_KEY`, `JWT_SECRET`, and production `CONTACT_KEY` must each be unique base64 encodings of 32 random bytes.
- No real SMS/email provider or teammate triage/chat/data files are available in this checkout. Demo verification is synthetic; provider integration remains unconfigured.
- The Docker image starts only `app.main:app`, with one worker and access logs disabled.
