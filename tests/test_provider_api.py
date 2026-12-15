"""Provider timeout, retry and error mapping at the HTTP level.

Each test swaps in a fake provider through FastAPI's dependency override, so no
real network or LLM is used and every failure is deterministic.
"""
import time

import pytest

from app.config import settings
from app.main import app
from app.providers import AnswerService, get_answer_service
from app.reliability import ProviderRejected, ProviderUnavailable, RetryPolicy

ASK = "/v1/ask"
BODY = {"question": "How do I reset VPN access?"}


class FakeProvider:
    def __init__(self, behaviour):
        self.behaviour, self.calls = behaviour, 0

    def search(self, question, corpus):
        self.calls += 1
        return self.behaviour(self.calls)


def install(provider, **policy_overrides):
    values = dict(timeout_seconds=0.3, max_retries=2, backoff_base_seconds=0.01, backoff_max_seconds=0.02)
    values.update(policy_overrides)
    app.dependency_overrides[get_answer_service] = lambda: AnswerService(provider, RetryPolicy(**values))
    return provider


def good_answer(_call):
    return "Reset it in the portal.", ["vpn.txt"]


def recovers_on_third_call(call):
    if call < 3:
        raise ProviderUnavailable("temporary outage")
    return good_answer(call)


def always_down(_call):
    raise ProviderUnavailable("database password is hunter2")   # must never reach the client


def too_slow(_call):
    time.sleep(1.0)
    return good_answer(_call)


# ---- retries ---------------------------------------------------------------

def test_provider_that_recovers_after_retries_returns_200(client, headers_for):
    provider = install(FakeProvider(recovers_on_third_call))
    response = client.post(ASK, headers=headers_for("reader"), json=BODY)
    assert response.status_code == 200
    assert response.json() == {"answer": "Reset it in the portal.", "sources": ["vpn.txt"]}
    assert provider.calls == 3


def test_provider_outage_returns_503_after_all_attempts(client, headers_for):
    provider = install(FakeProvider(always_down))
    response = client.post(ASK, headers=headers_for("reader"), json=BODY)
    assert response.status_code == 503
    assert response.headers["Retry-After"]
    assert provider.calls == 3                                  # 1 try + 2 retries
    error = response.json()["error"]
    assert error["status"] == 503 and error["request_id"]
    assert "hunter2" not in response.text                        # internal details stay hidden


def test_zero_retries_means_one_attempt(client, headers_for):
    provider = install(FakeProvider(always_down), max_retries=0)
    assert client.post(ASK, headers=headers_for("reader"), json=BODY).status_code == 503
    assert provider.calls == 1


# ---- timeouts --------------------------------------------------------------

def test_slow_provider_returns_504_quickly(client, headers_for):
    provider = install(FakeProvider(too_slow), timeout_seconds=0.1, max_retries=1)
    started = time.monotonic()
    response = client.post(ASK, headers=headers_for("reader"), json=BODY)
    assert response.status_code == 504
    assert response.headers["Retry-After"]
    assert provider.calls == 2
    assert time.monotonic() - started < 0.9                      # did not wait for the 1s provider
    assert response.json()["error"]["status"] == 504


def test_timeout_then_success_is_a_200(client, headers_for):
    def slow_once(call):
        if call == 1:
            time.sleep(0.6)
        return good_answer(call)

    provider = install(FakeProvider(slow_once), timeout_seconds=0.1)
    response = client.post(ASK, headers=headers_for("reader"), json=BODY)
    assert response.status_code == 200
    assert provider.calls == 2


# ---- permanent and unexpected failures -------------------------------------

def test_rejected_request_is_not_retried(client, headers_for):
    def rejected(_call):
        raise ProviderRejected("provider refused the request")

    provider = install(FakeProvider(rejected))
    assert client.post(ASK, headers=headers_for("reader"), json=BODY).status_code == 503
    assert provider.calls == 1


def test_unexpected_provider_crash_is_hidden(client, headers_for):
    def crash(_call):
        raise ValueError("secret stack detail")

    provider = install(FakeProvider(crash))
    response = client.post(ASK, headers=headers_for("reader"), json=BODY)
    assert response.status_code == 503
    assert "secret stack detail" not in response.text
    assert provider.calls == 1


# ---- streaming endpoint uses the same protection ---------------------------

def test_stream_endpoint_maps_timeout_to_504(client, headers_for):
    install(FakeProvider(too_slow), timeout_seconds=0.1, max_retries=0)
    assert client.post("/v1/ask/stream", headers=headers_for("reader"), json=BODY).status_code == 504


def test_stream_endpoint_returns_events_after_recovery(client, headers_for):
    install(FakeProvider(recovers_on_third_call))
    response = client.post("/v1/ask/stream", headers=headers_for("reader"), json=BODY)
    assert response.status_code == 200
    assert "event: sources" in response.text and "event: done" in response.text


# ---- ask endpoint basics with the real local provider ----------------------

def test_ask_requires_credentials(client):
    assert client.post(ASK, json=BODY).status_code == 401
    assert client.post(ASK, headers={"X-API-Key": "orbit-dev-key"}, json=BODY).status_code == 401


def test_ask_answers_from_an_uploaded_document(client, headers_for):
    client.post("/v1/documents", headers=headers_for("editor"),
                files={"file": ("vpn.txt", b"VPN access is reset from the self service portal.", "text/plain")})
    response = client.post(ASK, headers=headers_for("reader"), json=BODY)
    assert response.status_code == 200
    assert response.json()["sources"] == ["vpn.txt"]


def test_ask_without_matching_documents_says_so(client, headers_for):
    response = client.post(ASK, headers=headers_for("reader"), json={"question": "quantum banana"})
    assert response.status_code == 200
    assert response.json()["sources"] == []


# ---- the demo switch (PROVIDER_FAULT_MODE) used for Swagger screenshots ----

@pytest.mark.parametrize("mode,status", [("down", 503), ("slow", 504), ("flaky", 200)])
def test_fault_modes_from_settings(client, headers_for, monkeypatch, mode, status):
    monkeypatch.setattr(settings, "provider_fault_mode", mode)
    monkeypatch.setattr(settings, "provider_timeout_seconds", 0.1)
    monkeypatch.setattr(settings, "provider_max_retries", 2)
    monkeypatch.setattr(settings, "provider_backoff_base_seconds", 0.01)
    monkeypatch.setattr(settings, "provider_backoff_max_seconds", 0.02)
    response = client.post(ASK, headers=headers_for("reader"), json=BODY)
    assert response.status_code == status
