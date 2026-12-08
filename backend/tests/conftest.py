"""Fixtures for API tests (FastAPI TestClient against a temporary SQLite database)."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def app():
    import backend.app.models  # noqa: F401
    from backend.app.database.session import Base, engine
    from backend.app.main import app as fastapi_app

    Base.metadata.create_all(engine)
    return fastapi_app


@pytest.fixture(scope="session")
def client(app):
    with TestClient(app) as c:
        yield c


def _register(client, name="Test User"):
    email = f"user-{uuid.uuid4().hex[:10]}@example.com"
    password = "Str0ng-pass!"
    r = client.post("/api/auth/register", json={"email": email, "password": password, "full_name": name})
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    patients = client.get("/api/patients", headers=headers).json()
    return {"email": email, "password": password, "headers": headers, "patient_id": patients[0]["id"]}


@pytest.fixture()
def user(client):
    return _register(client)


@pytest.fixture()
def other_user(client):
    return _register(client, "Other User")


@pytest.fixture(scope="session")
def rag_index(app):
    """Build the full evidence index once with offline hash embeddings (~8 s)."""
    from backend.app.services.engine import get_core
    from backend.app.services.rag_service import get_rag

    rag = get_rag()
    if not rag.is_ready():
        rag.ingest(get_core().gen_df)
    return rag
