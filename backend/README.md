# Mishig Backend

This is the single FastAPI backend for Mishig. Hasu's L2, directory, fixed-text, chat, USSD, referrals, and statistics routes run alongside Marta's secure case-management routes in one app and one SQLite database.

Marta's `security/vault.py` is the only L1 vault. Survivors use a case ID plus access code to unlock a short-lived case session; staff cannot open private Level 1 cases. L2 contact details remain separately encrypted with `CONTACT_KEY`. Responses use `Cache-Control: no-store`; Docker runs one worker with access logs disabled.

## Run Locally (macOS/Linux)

From a terminal:

```sh
cd /path/to/project/backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -m security.scripts.gen_keys
# Replace the placeholder key lines in .env with generated values. Keep .env private.
python -m security.scripts.seed_demo

uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Open `http://127.0.0.1:8000/docs` for the interactive API documentation, or `http://127.0.0.1:8000/health` for the health check.

With `OTP_MODE=demo` and `DEMO_SHOW_OTP=1`, `/l2/verify/start` returns a demo code without logging the address or code. No SMS/email provider is configured. Generate unique base64 32-byte values for `MASTER_KEY`, `IDENTITY_KEY`, `JWT_SECRET`, and `CONTACT_KEY`; production startup rejects missing or invalid values. The app loads the backend-root `.env` automatically; never commit it or use demo OTP settings with real survivors.

Teammate integrations are read from sibling `triage/`, `ai/`, `data/`, and `shared/` folders at the project root. Those inputs are currently absent. Triage falls back to `high` and flags `TRIAGE_UNAVAILABLE`; directory and fixed-text return empty data; chat reports unavailable. No phone number, service, or safety text is fabricated.

## Run Tests

With the virtual environment active:

```sh
python -m pytest -q
```

## Run with Docker

Build from the project root, which must contain `backend/`. The `triage/`, `ai/`, `data/`, and `shared/` folders are copied when present; missing folders are created empty.

```sh
cd /path/to/project

docker build -f backend/Dockerfile -t mishig-backend .
docker run --rm -p 8000:8000 --env-file backend/.env mishig-backend
```

The container listens on port `8000`. Supply the root `.env` values through your deployment environment and persist the configured SQLite database and encrypted upload directory.

## Contracts with Teammates

- Nejat: `triage/score.py` `score_answers(answers)` -> `{"tier": "critical|high|medium|low", "score": int}`; `data/services.csv` columns `id,name_en,name_am,name_om,type,region,phone,verified`; `shared/fixed_text.json` keys `emergency`, `l1_code_warning`, `l2_acknowledgement`, `l2_repeat_message`, `ussd`.
- Ayantu: `ai/assistant.py` `chat(message, lang)` -> `{"reply": str}`.
- Kenean: `/l1/record` is multipart form (`text`, `lang`, `files`); his origin must be in `CORS_ORIGINS`.
- Marta: keep `create_case`, `open_case`, `require_staff` names.

## Core Routes

- `POST /l1/record` creates an encrypted L1 case; `POST /l1/open` and `POST /l1/verify` take `case_id` and `access_code` in JSON; `POST /l1/delete` requires the survivor bearer token.
- Marta's native `/api/cases...`, `/api/auth...`, `/api/staff...`, `/api/admin...`, and `/api/audit...` routes are registered in the same app.
- `POST /l2/verify/start` and `POST /l2/verify/confirm` verify a contact number; `POST /l2/request` creates an L2 support request after consent and verification.
- `GET /directory` lists services and marks unverified phone values as `UNVERIFIED`.
- `GET /fixed-text` returns shared safety text; `POST /chat` forwards only the message and language to the assistant integration.
- `GET /staff/l2/queue` and `POST /staff/l2/{ticket}/status` provide the staff queue and status update.

See [docs/API_CONTRACT.md](docs/API_CONTRACT.md) for all routes and authorization requirements.
