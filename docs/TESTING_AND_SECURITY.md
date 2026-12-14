# Testing and Security Notes

## Automated tests
Run `pytest -q`. The test suite covers liveness/readiness, API-key rejection, JWT login, role-based access, question persistence, validation errors, and report idempotency.

## Manual checks recommended before final evaluation
- Try a malformed and expired JWT.
- Try an unsupported upload extension and an upload larger than MAX_UPLOAD_MB.
- Upload a UTF-8 TXT knowledge document, then call `/v1/ask` with matching terms.
- Call `/v1/ask/stream` and inspect the `sources`, `token`, and `done` events.
- Create a report twice with the same `Idempotency-Key`, then inspect its job status.
- Use a Reader token against `/v1/admin/cleanup` and confirm HTTP 403.
- Stop the database and verify `/ready` returns HTTP 503.

## Production hardening still required
Use secret management, HTTPS, a shared rate limiter, durable queue workers, PostgreSQL migrations, antivirus/content scanning, robust PDF parsing, audit logging, token revocation/rotation, and stronger authorization policies.
