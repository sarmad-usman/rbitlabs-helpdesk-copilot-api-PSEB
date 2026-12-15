Put your Swagger UI screenshots in this folder (PNG). Suggested set, one per file:

01_swagger_overview.png         /docs showing all endpoints
02_login_and_authorize.png      POST /v1/auth/token 200, then the Authorize dialog
03_role_403_reader.png          reader calling POST /v1/questions -> 403
04_upload_valid_201.png         editor uploading sample_docs/vpn_policy.md -> 201
05_upload_invalid_415.png       sample_docs/invalid/fake_manual.pdf -> 415
06_upload_oversize_413.png      file bigger than MAX_UPLOAD_MB -> 413
07_ask_200.png                  /v1/ask with sources
08_provider_flaky_200.png       PROVIDER_FAULT_MODE=flaky -> 200 (and the server log showing retries)
09_provider_slow_504.png        PROVIDER_FAULT_MODE=slow  -> 504 with Retry-After
10_provider_down_503.png        PROVIDER_FAULT_MODE=down  -> 503
11_report_idempotency.png       same Idempotency-Key twice -> same job id
12_rate_limit_429.png           429 with Retry-After
13_pytest_results.png           terminal showing the full pytest run
