# Testing and Security Notes

## Automated tests
Run `pytest -q`, or `.\run_tests.ps1` to also save the output in `test_results/`. See the README table for what each file covers.

Tests use a temporary SQLite database and a temporary upload folder, so they never touch `data/` or `uploads/`. Provider failures are produced by fake providers, so no network is needed and results are repeatable.

## Manual checks (Swagger UI)
- Malformed and expired JWT: expect 401.
- Reader token on `/v1/admin/cleanup`: expect 403.
- Upload each file in `sample_docs/invalid/`: expect 415 or 400. Upload a file larger than `MAX_UPLOAD_MB`: expect 413.
- Upload `sample_docs/vpn_policy.md`, then ask "How do I connect to the VPN?" on `/v1/ask`.
- Set `PROVIDER_FAULT_MODE` to `flaky`, `slow`, `down` and call `/v1/ask`: expect 200, 504, 503.
- Create a report twice with the same `Idempotency-Key`: expect the same job id.
- Call `/v1/ask/stream` and inspect the `sources`, `token` and `done` events.

## Security measures in this project
- Passwords hashed with bcrypt, JWT with expiry, API key on service routes, role checks on every write route.
- Uploads: extension allow list, content type check, signature check, size limit, UTF-8 check, random storage name, resolved path check, nothing written before validation passes.
- Errors never include stack traces, secrets or provider internals; each carries a request id.
- `.env`, databases and uploaded files are git ignored.

## Production hardening still required
Secret management, HTTPS, a shared rate limiter, durable queue workers, PostgreSQL migrations, antivirus scanning, robust PDF parsing, audit logging, token revocation and rotation, stronger authorization policies.
