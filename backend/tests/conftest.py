"""Test fixtures.

By default tests run against a throw-away SQLite database with no Redis (in-process rate limiter, eager Celery).
To run the same suite against real services:
    TEST_DATABASE_URL=postgresql+psycopg://... TEST_REDIS_URL=redis://... pytest
"""

import os
import tempfile

_tmpdir = tempfile.mkdtemp(prefix="autoops-test-")
os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmpdir}/test.db"),
        "REDIS_URL": os.environ.get("TEST_REDIS_URL", ""),
        "JWT_SECRET_KEY": "test-secret-key-that-is-long-enough-for-hs256-0123456789",
        "BOOTSTRAP_ADMIN_EMAIL": "admin@example.com",
        "BOOTSTRAP_ADMIN_PASSWORD": "Admin-Passw0rd!",
        "RATE_LIMIT_LOGIN_PER_MINUTE": "5",
        "PROMETHEUS_URL": "",
        "JENKINS_URL": "",
        "LOKI_URL": "",
        "GITHUB_TOKEN": "",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.rate_limit import limiter  # noqa: E402
from app.core.redis import get_redis  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.services import integrations  # noqa: E402

ADMIN = ("admin@example.com", "Admin-Passw0rd!")


@pytest.fixture(autouse=True)
def _fresh_state():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.reset()
    integrations._cache = None
    client = get_redis()
    if client is not None:
        for key in client.scan_iter("ratelimit:*"):
            client.delete(key)
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:  # runs lifespan → seeds roles + bootstrap admin
        yield c


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


def login(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def admin_headers(client):
    return login(client, *ADMIN)


def _make_user(client, admin_headers, role: str) -> dict[str, str]:
    email, password = f"{role}@example.com", f"{role.title()}-Passw0rd!"
    resp = client.post(
        "/api/v1/users", headers=admin_headers, json={"email": email, "password": password, "role": role}
    )
    assert resp.status_code == 201, resp.text
    return login(client, email, password)


@pytest.fixture
def developer_headers(client, admin_headers):
    return _make_user(client, admin_headers, "developer")


@pytest.fixture
def viewer_headers(client, admin_headers):
    return _make_user(client, admin_headers, "viewer")
