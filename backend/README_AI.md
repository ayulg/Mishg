# Mishg AI Assistant — Ayantu Upgrade

FastAPI support-information assistant for English, Amharic and Afaan Oromo.
It retrieves **approved knowledge only**, checks a limited set of urgent phrases,
refuses private-case lookups, and optionally uses an OpenAI-compatible model.
If the provider is unavailable, it returns approved source text instead.

## Safety boundary

This is an informational prototype, not an emergency service, professional risk
assessment, legal service, counselling service, or case-management system. It
does not access private survivor reports. A missing safety flag does not mean a
person is safe. The frontend must independently show verified support routes.

Amharic and Afaan Oromo urgent phrase lists remain empty until reviewed by fluent
speakers and a safeguarding reviewer. Do not populate them with machine-translated
guesses.

## Features
- FastAPI `/api/chat` endpoint and OpenAPI docs.
- Strict request validation and explicit `en`, `am`, `om` selection.
- Hybrid retrieval: optional multilingual embeddings + weighted lexical ranking; approved records only.
- Configurable OpenAI-compatible provider with timeout and output validation.
- Grounding prompt that treats user messages as untrusted input.
- Deterministic approved-content fallback when provider fails.
- Fixed urgent/private-case responses; no LLM call for those paths.
- Per-process chat rate limiting.
- `/health` and `/ready` endpoints.
- Automated tests for retrieval, language filtering, safety and fallback.

## Honest limitations
- Semantic retrieval is optional and requires a multilingual embedding model configured through `AI_EMBEDDING_MODEL`; without it, weighted lexical retrieval is used.
- Afaan Oromo cannot reliably be auto-detected from English.
- No comprehensive multilingual emergency detection.
- The current knowledge base contains unapproved sample entries.
- An LLM prompt cannot guarantee zero hallucinations.
- In-memory rate limiting is not shared across multiple workers.

## Windows PowerShell setup
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```
Open `http://127.0.0.1:8000/docs`, `/health`, and `/ready`.
Run `pytest -q`.

## Configure a provider
Set `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL`, and optionally
`AI_EMBEDDING_MODEL`, `AI_SEMANTIC_MIN_SCORE`, and `AI_TIMEOUT_SECONDS` in a local `.env`. The base URL is the provider API base,
not the full `/chat/completions` path. The configured embedding model must be
validated for all three target languages; otherwise leave it blank and lexical
retrieval remains active. Never commit `.env` or expose credentials
to the frontend.

## Knowledge approval
Every record must have a unique ID, topic, language, question, answer, keywords,
source name and URL, reviewer, review date, and `approved: true` only after
factual, safeguarding and language review. Existing sample entries are unapproved.

## Response metadata
`retrieval_method` values: `safety_rule`, `private_case_guard`, `no_match`,
`weighted_keyword`, `hybrid_semantic`, `approved_fallback`.
`grounded: true` means approved records were retrieved, not that every generated
sentence is guaranteed accurate. Display source metadata and the disclaimer.

## Production work still required
1. Native-speaker and safeguarding review of all translations and safety phrases.
2. Verified support directory and source ownership/review dates.
3. Provider privacy and data-retention review.
4. Shared Redis/gateway rate limiting for multi-worker deployments.
5. Security and abuse testing, monitoring and incident-response planning.
6. Human review and release approval before a real-world pilot.
