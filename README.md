# Module 8: Orbit Labs Production-Style AI Backend API

**Student:** Muhammad Sarmad Usman
**Training ID:** TRN-2026-000296
**Project domain:** Orbit Labs IT Helpdesk Copilot
**GitHub:** https://github.com/sarmad-usman/rbitlabs-helpdesk-copilot-api-PSEB

A FastAPI backend for the Orbit Labs helpdesk idea from Module 7. It has JWT login, roles, a database, secure document upload, a knowledge answer endpoint, background report jobs, rate limiting and standard error responses.

## What changed in this resubmission

The reviewer asked for three things. Here is where each one lives.

| Review request | What was done | Where |
|---|---|---|
| Show that provider timeouts and retries are handled | Every provider call now runs under a **real** timeout (the API stops waiting), transient failures are retried with exponential backoff and jitter, permanent errors are not retried, and failures map to **504** (timed out) or **503** (unavailable) with a `Retry-After` header. The provider no longer touches the database session. | `app/reliability.py`, `app/providers.py`, `app/routers/ask.py`, `tests/test_reliability.py`, `tests/test_provider_api.py` |
| Add tests for invalid uploads | Validation moved to its own module and runs **before** anything is written to disk. About 60 test cases cover bad extensions, wrong content type, oversize, empty and blank files, spoofed PDFs, binaries renamed to `.txt`, non UTF-8 text, and path traversal names. | `app/uploads.py`, `tests/test_upload_validation.py`, `tests/test_upload_api.py` |
| Include the original pytest suite results | The original 7 tests in `tests/test_api.py` are kept. One line in the rate limit test changed because the limiter moved into its own class. `run_tests.ps1` saves the original suite and the full suite results to `test_results/`. | `test_results/`, `run_tests.ps1` |

Other fixes made while doing this: tests now get a clean database and a reset rate limiter for every test (before, tests shared state), `pytest.ini` makes `pytest` work from the project root, the 429 response now reports the real `Retry-After` and request id, and unexpected crashes return a safe 500 with a request id.

## Features

- Versioned routes under `/v1`, SQLModel + SQLite persistence
- API key on service endpoints (`X-API-Key`) and JWT bearer tokens
- Roles: Reader, Editor, Admin
- Question CRUD with ownership rules
- Secure `.txt`, `.md`, `.pdf` upload (see "Upload validation")
- Document grounded answers (`/v1/ask`, `/v1/ask/stream`) with provider timeout and retry
- Background report jobs with `Idempotency-Key`
- Request id middleware, consistent JSON errors
- Sliding window rate limit with HTTP 429 and `Retry-After`
- `/health` and `/ready`

## Installation (Windows PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

macOS or Linux: `python3 -m venv .venv && source .venv/bin/activate`, then the same `pip install` and `cp .env.example .env`.

Open Swagger UI at http://127.0.0.1:8000/docs

Demo accounts (created automatically, development only):

| Username | Password | Role |
|---|---|---|
| admin | AdminPass123! | Admin |
| editor | EditorPass123! | Editor |
| reader | ReaderPass123! | Reader |

Development API key: `orbit-dev-key`. Change every secret before any real deployment. `.env` is git ignored; only `.env.example` is committed.

## Authentication in Swagger

1. `POST /v1/auth/token` with a username and password, copy `access_token`.
2. Click **Authorize** and paste the token. Enter `orbit-dev-key` for the `X-API-Key` header on each protected call.

Role policy: Reader reads and asks. Editor also creates and deletes questions, uploads documents and queues reports. Admin can do everything, including `/v1/admin/cleanup`.

## Provider timeout and retry

```
request -> AnswerService -> call_with_retries -> call_with_timeout -> provider.search()
```

| Setting (`.env`) | Default | Meaning |
|---|---|---|
| `PROVIDER_TIMEOUT_SECONDS` | 2.0 | Hard limit for one attempt |
| `PROVIDER_MAX_RETRIES` | 2 | Extra attempts after the first (3 in total) |
| `PROVIDER_BACKOFF_BASE_SECONDS` | 0.2 | Wait before retry n is `base * 2^(n-1)` plus up to 10% jitter |
| `PROVIDER_BACKOFF_MAX_SECONDS` | 2.0 | Upper limit for one wait |

| Situation | Retried? | Response |
|---|---|---|
| Timeout or temporary failure, then success | yes | 200 |
| Timeout on every attempt | yes, then stop | 504 + `Retry-After` |
| Provider unavailable on every attempt | yes, then stop | 503 + `Retry-After` |
| Provider refuses the request (permanent) | no | 503 |
| Unexpected bug inside the provider | no | 503, details only in server logs |

Notes: Python threads cannot be killed, so a timed out attempt may finish in the background; the thread pool is capped at 32. A real network provider (for example an LLM API) should also set its own client timeout so the socket closes. Every failed attempt is logged by the `orbit.provider` logger.

### Show it in Swagger (for screenshots)

Set `PROVIDER_FAULT_MODE` in `.env`, restart, and call `POST /v1/ask`:

| Mode | What happens | Result |
|---|---|---|
| `flaky` | first 2 attempts fail, the third works | 200 (retries worked) |
| `slow` | every attempt is slower than the timeout | 504 |
| `down` | every attempt fails | 503 |
| `off` | normal | 200 |

Watch the server console to see each attempt logged. Set it back to `off` afterwards.

## Upload validation

All checks run before the file is written. Files are stored under a random name, never the client's name.

| Problem | Status |
|---|---|
| Missing or unsafe file name (empty, null byte) | 400 |
| Empty file, or text file with only whitespace | 400 |
| Text that is not UTF-8 | 400 |
| Extension not `.txt`, `.md`, `.pdf` | 415 |
| Declared content type does not match the extension | 415 |
| PDF that does not start with `%PDF-` (spoofed) | 415 |
| `.txt`/`.md` that contains binary data (for example a renamed program or zip) | 415 |
| Larger than `MAX_UPLOAD_MB` | 413 |
| Name like `../../x.txt` | accepted as `x.txt`; stored under a random name inside `uploads/` |

Ready made files for demos are in `sample_docs/` (valid) and `sample_docs/invalid/` (each one should be rejected).

## Testing

```powershell
pytest -q                 # everything
.\run_tests.ps1           # original suite + full suite, results saved to test_results\
```

| File | Covers | Needs FastAPI |
|---|---|---|
| `tests/test_api.py` | **Original suite**: health, API key, login, roles, questions, validation errors, idempotency, rate limit | yes |
| `tests/test_reliability.py` | timeout, retry count, backoff values, permanent and unexpected errors, logging | no |
| `tests/test_provider_api.py` | 200 after recovery, 503, 504, `Retry-After`, hidden internals, streaming, fault modes | yes |
| `tests/test_upload_validation.py` | every invalid upload rule | no |
| `tests/test_upload_api.py` | upload endpoint: roles, invalid files rejected and nothing stored, oversize, traversal | yes |
| `tests/test_jobs.py` | background job completes, idempotency, role checks, admin cleanup | yes |
| `tests/test_ratelimit.py` | sliding window and `Retry-After` | no |

Saved results are in `test_results/`:

- `pytest_original_suite.txt` and `pytest_full_suite.txt`: produced by `run_tests.ps1`
- `pytest_core_modules_sandbox.txt`: the 64 framework free tests, passed when the project was prepared

## Project layout

```text
app/
  main.py          app, middleware, startup
  config.py        settings from .env
  database.py      engine and sessions
  models.py        tables
  schemas.py       request/response models
  security.py      API key, JWT, roles
  errors.py        JSON error handlers
  ratelimit.py     sliding window limiter
  reliability.py   timeout, retry, backoff
  providers.py     knowledge provider, fault injection, AnswerService
  uploads.py       upload validation rules
  services.py      background report job
  routers/         auth, questions, documents, ask, reports, admin
tests/             pytest suite
sample_docs/       demo files (valid and invalid)
screenshots/       Swagger UI screenshots
test_results/      saved pytest output
docs/              testing and security notes
```

## Production notes

The rate limiter, SQLite and in-process background jobs are fine for this assignment but not for production. Use Redis for rate limits, PostgreSQL with migrations, and a real queue (Celery, RQ) for jobs. PDF text extraction is intentionally basic. Add antivirus scanning for uploads, secret management, HTTPS and token revocation before going live.
