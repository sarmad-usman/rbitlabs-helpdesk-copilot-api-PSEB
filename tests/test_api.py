def auth_headers(client, username="admin", password="AdminPass123!"):
    response = client.post("/v1/auth/token", data={"username": username, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}", "X-API-Key": "orbit-dev-key"}

def test_health_and_readiness(client):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["status"] == "ready"

def test_missing_api_key_is_rejected(client):
    response = client.get("/v1/questions")
    assert response.status_code == 401

def test_create_and_list_question(client):
    headers = auth_headers(client, "editor", "EditorPass123!")
    created = client.post("/v1/questions", headers=headers,
                          json={"title": "VPN access issue", "body": "VPN fails after password reset"})
    assert created.status_code == 201
    listed = client.get("/v1/questions", headers=headers)
    assert listed.status_code == 200
    assert listed.json()[0]["title"] == "VPN access issue"

def test_reader_cannot_create_question(client):
    headers = auth_headers(client, "reader", "ReaderPass123!")
    response = client.post("/v1/questions", headers=headers,
                           json={"title": "Need access", "body": "Please grant access to the build server"})
    assert response.status_code == 403

def test_invalid_login(client):
    response = client.post("/v1/auth/token", data={"username": "admin", "password": "wrong"})
    assert response.status_code == 401

def test_report_idempotency(client):
    headers = auth_headers(client)
    headers["Idempotency-Key"] = "report-key-0001"
    first = client.post("/v1/reports", headers=headers)
    second = client.post("/v1/reports", headers=headers)
    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["id"] == second.json()["id"]

def test_validation_error(client):
    headers = auth_headers(client, "editor", "EditorPass123!")
    response = client.post("/v1/questions", headers=headers, json={"title": "x", "body": ""})
    assert response.status_code == 422
    assert "request_id" in response.json()["error"]


def test_rate_limit_returns_429(client, monkeypatch):
    from app.config import settings
    import app.main as m; [v.clear() for v in vars(m).values() if isinstance(v, dict)]; monkeypatch.setattr(settings, "rate_limit_per_minute", 1)
    first = client.get("/v1/questions", headers={"X-API-Key": "orbit-dev-key"})
    second = client.get("/v1/questions", headers={"X-API-Key": "orbit-dev-key"})
    assert first.status_code in (401, 200)
    assert second.status_code == 429
