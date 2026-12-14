import os
import tempfile
import pytest
from fastapi.testclient import TestClient

@pytest.fixture()
def client(monkeypatch, tmp_path):
    db = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db}")
    # Import after environment override so settings point to the temporary database.
    from app.main import app
    with TestClient(app) as test_client:
        yield test_client
