# Mishig integrated frontend (hackathon prototype)

This is a complete replacement **frontend** folder, assembled from the latest available UI updates and checked against the four files supplied on December 5, 2026. Use fictional data in every mode. This is not a production survivor service, a privacy audit, or a tested medical/legal service.

## 1. Start the frontend on Windows

Extract the ZIP. Open the `Mishig_Integrated_Frontend` folder in VS Code. Keep your previous folder as a backup. Open a PowerShell terminal in the extracted folder (the one containing `package.json`).

```powershell
npm install
npm test
npm run build
npm run dev -- --port 5180
```

Open http://localhost:5180. The neutral DailyFeed cover appears first. Tap the three dots twice within 1.5 seconds to enter Mishig. High Contrast intentionally removes the illustration. The homepage image is included at `public/mishig-hero.webp`. On phones it appears as a separate illustration to preserve text contrast.

By default all workflows run locally with fictional demo data. The AI assistant accepts text and records audio locally; no real AI or transcription is connected in this mode. Refresh or Quick Exit loses local demo records. Quick Exit goes to TikTok and does not erase browser history or already submitted server records.

## 2. Optional test backend integration

The uploaded ALX project already embeds the security module. Do **not** run the standalone security ZIP as a third server. Do not copy the standalone security ZIP's `.env`, database, environment or secret keys into the frontend. Keep both Python projects in distinct folders and virtual environments. Their Python packages are both named `app`, so use separate terminals and working directories.

### Terminal A: ALX case and security backend (port 8000)

Extract `ALX 3(2).zip`. Open its `ALX/backend` directory. Follow its README for setup, including generating unique keys. The example below uses the virtual environment directly to avoid PowerShell execution-policy issues.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m security.scripts.gen_keys
```

Use the generated key values in the backend `.env`; follow the backend instructions for a distinct CONTACT_KEY and PEPPER as well. Never place these values in React or share them. Set `VERIFICATION_MODE=otp`, `OTP_MODE=demo`, `DEMO_SHOW_OTP=1`, `DEMO_MODE=1`, and `CORS_ORIGINS=http://localhost:5180` for this synthetic demonstration. Then start:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Health check: http://127.0.0.1:8000/health

### Terminal B: Ayantu AI and Nejat triage (port 8001)

Extract `mishg(2).zip`. Open its `mishg` directory, separate from ALX.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ALLOWED_ORIGINS='http://localhost:5180'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --no-access-log
```

Health: http://127.0.0.1:8001/health. Readiness: http://127.0.0.1:8001/ready.
The AI module has approved-knowledge retrieval and an optional external provider. Configure `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL` only in the AI backend environment if your team approves its use for fictional test questions. Never put provider credentials in Vite environment variables. The model is optional; retrieval or safety fallback is not a generative model. There is no uploaded audio transcription endpoint.

### Terminal C: frontend integration settings

In the frontend root, create `.env.local` (not in `src`) from `.env.example`:

```powershell
Copy-Item .env.example .env.local
```

Open `.env.local` in VS Code and change these lines to enable both test connections:

```dotenv
VITE_DEMO_MODE=false
VITE_AI_MODE=backend
CASE_PROXY_TARGET=http://127.0.0.1:8000
AI_PROXY_TARGET=http://127.0.0.1:8001
VITE_API_BASE_URL=
VITE_AI_BASE_URL=
VITE_TRANSCRIBE_PATH=
```

Restart Vite after editing. The Vite dev proxy forwards `/case-api` to ALX and `/ai-api` to the AI server. This is a local dev setup, not a production reverse proxy. You may enable AI independently (`VITE_DEMO_MODE=true`, `VITE_AI_MODE=backend`).

## 3. Implemented contracts

| UI | Backend contract |
|---|---|
| New anonymous record | POST `/l1/record`, multipart `text`, `lang`, `files` |
| Reopen record | POST `/l1/open`, JSON `case_id`, `access_code` |
| Record history | GET `/api/cases/me/retaliation`, GET `/api/cases/me/evidence`, case bearer token |
| Append event or retaliation | POST `/l1/append`, `kind`, `text`, case bearer token |
| Add evidence | POST `/api/cases/me/evidence`, multipart `file`, bearer token |
| Delete and lock | POST `/l1/delete`, POST `/api/cases/me/logout`, bearer token |
| Phone verification | POST `/l2/verify/start` (`contact`), `/l2/verify/confirm` (`contact`, `code`, `verification_token`) |
| Legal referral request | POST `/l2/request`, `contact`, `lang`, `consent`, `needs:['referral']`, `answers`, `token` |
| Ticket tracking | GET `/l2/status/{ticket}` |
| Directory | GET `/directory`, only rows marked verified with usable numbers are shown |
| Assistant | POST `/api/chat`, `message`, `language`, read `answer`, `answer_language`, `sources`, `safety_flag`, `disclaimer` |
| Optional six-question needs guidance | POST `/api/triage/evaluate`, `answers`, `language`; supplied AI triage configuration included locally |

No L1 data or access credentials are passed to the assistant. Chat and case credentials stay in component memory, not localStorage. The prototype has no professional login portal. Anonymous psychological guidance and optional triage need no login; anonymous counselling is a mockup. Legal requests require phone verification; the live test route is a case-officer referral, not a lawyer appointment. Name/email/sample Fayda upload exist only in the local demonstration; ALX's referral route does not accept those fields. Fayda production verification is not connected.

The documentation originally places identified support at Level 2. The later user requirement makes psychological guidance open and verification specific to legal referrals. The anonymous psychological support mockup reflects that change without bypassing backend authorization. The two triage sets are kept separate: documentation's five-question legal intake and AI's six-question informational routing. The ALX adapter expects `triage.score` which is not in its checkout; its fallback handles urgency conservatively, and the frontend does not claim the separate AI score is applied to the case-officer queue.

## 4. Checks and known gaps

- Existing Node tests cover translations, Quick Exit, demo records and referral workflow, and sample profile validation. All thirteen passed (nine existing tests and four new static contract checks) in the assembly environment. JavaScript/JSX parse, CSS parse and relative imports checked. Vite build and browser/end-to-end testing remain unverified: npm registry was unreachable and Vite was not installed in the assembly environment.
- Audio recording needs browser microphone permission; playback depends on local speech voices. Transcription is disabled until an actual endpoint exists. Browser audio is not automatically uploaded.
- No verified service directory CSV was included in ALX. Do not publish draft emergency numbers. The directory UI stays empty until the team verifies and supplies them.
- A live counselling workflow, lawyer-specific role, appointment booking, real SMS/email, Fayda approval, client-side-only encryption, full staff UI and production authorization/security audit remain separate work.
- ALX stores test records on its server. Quick Exit cannot revoke all server sessions or erase prior submissions. Backend sessions expire; explicit Lock attempts logout. No real survivor data should be used. Ticket tracking currently uses the server's ticket-in-path contract; it requires further authorization and logging review before a pilot.
- Amharic and Afaan Oromoo translations are draft and need native-speaker review. All assets are local; the supplied artwork is a cropped illustration rather than the exact full reference design.
