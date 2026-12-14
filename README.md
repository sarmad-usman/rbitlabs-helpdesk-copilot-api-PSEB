# Module 8 — Orbit Labs Production-Style AI Backend API

**Student:** Muhammad Sarmad Usman  
**Training ID:** TRN-2026-000296  
**Project domain:** Orbit Labs IT Helpdesk Copilot

This submission extends the Orbit Labs helpdesk-copilot idea into a production-style FastAPI backend. The public Module 7 repository describes a synthetic IT-support domain, document search, tickets, assets, users, tasks, and a bounded tool-using assistant. This Module 8 implementation adds API architecture, persistence, authentication, roles, rate limiting, uploads, background jobs, provider reliability, standardized errors, and tests.

## Features

- Versioned FastAPI routes under `/v1`
- SQLModel + SQLite persistence
- API-key protection for service endpoints
- JWT bearer tokens with Reader, Editor, and Admin roles
- Question CRUD and ownership-aware access
- Secure `.txt`/`.md`/`.pdf` document upload with size and filename checks
- Document-grounded answer endpoint with a local retrieval provider
- Provider timeout/retry handling and safe public errors
- Background report generation with job status and idempotency key
- Request ID middleware and consistent error responses
- Process-local sliding-window rate limiting with HTTP 429 and Retry-After (use Redis for multi-worker production)
- Health/readiness endpoints
- SSE-style answer stream endpoint
- Pytest API tests

## Quick start (Windows PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

Open Swagger UI at `http://127.0.0.1:8000/docs`.

For the demo accounts, the API creates:
- `admin / AdminPass123!` — Admin
- `editor / EditorPass123!` — Editor
- `reader / ReaderPass123!` — Reader

The development API key is `orbit-dev-key`. Change all demo credentials and secrets before deployment.

## Test

```powershell
pytest -q
```

## Important endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/ready` | Database readiness |
| POST | `/v1/auth/token` | Issue JWT |
| POST | `/v1/questions` | Create question |
| GET | `/v1/questions` | List questions |
| GET | `/v1/questions/{id}` | Get question |
| DELETE | `/v1/questions/{id}` | Delete question (Editor/Admin) |
| POST | `/v1/documents` | Upload knowledge document |
| GET | `/v1/documents` | List documents |
| POST | `/v1/ask` | Grounded answer |
| POST | `/v1/ask/stream` | Stream answer events |
| POST | `/v1/reports` | Queue report job |
| GET | `/v1/jobs/{id}` | Job status |
| POST | `/v1/admin/cleanup` | Admin cleanup |

## Authentication

1. Send `POST /v1/auth/token` with form fields `username` and `password`.
2. Copy `access_token`.
3. In Swagger, click **Authorize** and enter `Bearer <token>`.
4. Include header `X-API-Key: orbit-dev-key` on protected API requests.

Role policy:
- Reader: read questions/documents and ask questions.
- Editor: Reader permissions plus create/delete questions and upload documents.
- Admin: all permissions, including cleanup.

## Architecture

```text
app/
  main.py              application, middleware, startup
  config.py            settings
  database.py          SQLModel engine/session
  models.py            persistent tables
  schemas.py           request/response models
  security.py          API key, JWT, role dependencies
  errors.py            normalized API errors
  providers.py         retrieval/provider adapter
  services.py          business logic and background work
  routers/
    auth.py
    questions.py
    documents.py
    ask.py
    reports.py
    admin.py
tests/
  conftest.py
  test_api.py
data/                   SQLite database is created here
uploads/                validated uploaded documents
```

## Reliability and security notes

- Uploads are restricted by extension, size, generated storage names, and resolved-path checks.
- Uploaded text is indexed locally for the demo. PDF extraction is intentionally basic and safely falls back to metadata when extraction is unavailable.
- The local provider returns answers only from retrieved document excerpts; it does not call an external LLM.
- Provider calls have a timeout and bounded retry loop.
- Error responses do not expose stack traces or secrets.
- The demo rate limiter is process-local; deploy behind a shared Redis limiter for multiple workers.
- SQLite is suitable for local evaluation. Use PostgreSQL for production.
- Background jobs run in FastAPI's process for assignment demonstration. Use Celery/RQ/Redis or a managed queue for production durability.
- JWT/API key values shown here are development credentials only.

## Smoke test

Run the app, then:

```powershell
python smoke_test.py
```

## Submission contents

This ZIP includes source code, tests, environment template, setup documentation, and a smoke-test script. It intentionally excludes virtual environments, local databases, uploaded files, and secrets.
