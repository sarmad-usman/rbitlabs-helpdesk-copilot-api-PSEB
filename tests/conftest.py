"""Shared pytest setup.

The environment is configured BEFORE the app is imported so that the test run
uses a throw-away SQLite database and upload folder, never the real ones.
Modules that need no web framework (reliability, uploads, ratelimit) are tested
without importing the app at all.
"""
import os
import tempfile
from pathlib import Path

import pytest

_TEST_DIR = Path(tempfile.mkdtemp(prefix="orbit_tests_"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DIR / 'test.db'}"
os.environ["UPLOAD_DIR"] = str(_TEST_DIR / "uploads")
os.environ["JWT_SECRET"] = "test-only-secret-not-used-anywhere-else"
os.environ["API_KEYS"] = "orbit-dev-key"
os.environ["PROVIDER_FAULT_MODE"] = "off"

API_KEY = "orbit-dev-key"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """A TestClient whose questions, documents and jobs are empty at the start of every test."""
    from fastapi.testclient import TestClient
    from sqlmodel import Session, SQLModel, select

    from app.config import settings
    from app.database import engine
    from app.main import app
    from app.models import Document, Job, Question
    from app.ratelimit import limiter

    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:     # empty every data table; demo users stay (seeded by app startup)
        for model in (Question, Document, Job):
            for row in session.exec(select(model)).all():
                session.delete(row)
        session.commit()
    limiter.reset()
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "rate_limit_per_minute", 1000)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def upload_dir(tmp_path):
    return tmp_path / "uploads"


@pytest.fixture()
def headers_for(client):
    """headers_for("editor") -> Authorization + X-API-Key headers for a demo user."""
    passwords = {"admin": "AdminPass123!", "editor": "EditorPass123!", "reader": "ReaderPass123!"}

    def make(username: str) -> dict:
        response = client.post("/v1/auth/token", data={"username": username, "password": passwords[username]})
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['access_token']}", "X-API-Key": API_KEY}

    return make
