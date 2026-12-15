"""Background report jobs, idempotency and admin access."""


def with_key(headers, key):
    return {**headers, "Idempotency-Key": key}


def test_report_job_runs_in_the_background_and_completes(client, headers_for):
    headers = with_key(headers_for("editor"), "job-complete-001")
    created = client.post("/v1/reports", headers=headers)
    assert created.status_code == 202
    job = client.get(f"/v1/jobs/{created.json()['id']}", headers=headers).json()
    assert job["status"] == "completed"
    assert "Questions in database" in job["result"]
    assert job["finished_at"] is not None


def test_same_idempotency_key_returns_the_same_job(client, headers_for):
    headers = with_key(headers_for("admin"), "job-same-key-01")
    first = client.post("/v1/reports", headers=headers).json()
    second = client.post("/v1/reports", headers=headers).json()
    assert first["id"] == second["id"]


def test_different_keys_create_different_jobs(client, headers_for):
    base = headers_for("admin")
    first = client.post("/v1/reports", headers=with_key(base, "job-key-aaaa-1")).json()
    second = client.post("/v1/reports", headers=with_key(base, "job-key-bbbb-2")).json()
    assert first["id"] != second["id"]


def test_reader_cannot_queue_reports(client, headers_for):
    assert client.post("/v1/reports", headers=with_key(headers_for("reader"), "job-reader-001")).status_code == 403


def test_idempotency_key_length_is_validated(client, headers_for):
    assert client.post("/v1/reports", headers=with_key(headers_for("admin"), "short")).status_code == 400


def test_idempotency_key_header_is_required(client, headers_for):
    assert client.post("/v1/reports", headers=headers_for("admin")).status_code == 422


def test_unknown_job_returns_404(client, headers_for):
    assert client.get("/v1/jobs/99999", headers=headers_for("reader")).status_code == 404


def test_admin_cleanup_is_admin_only(client, headers_for):
    assert client.post("/v1/admin/cleanup", headers=headers_for("reader")).status_code == 403
    assert client.post("/v1/admin/cleanup", headers=headers_for("editor")).status_code == 403
    assert client.post("/v1/admin/cleanup", headers=headers_for("admin")).status_code == 200
