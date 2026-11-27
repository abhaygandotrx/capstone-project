from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings
from app.core.security import decrypt_secret, encrypt_secret, hash_password, verify_password
from tests.conftest import ADMIN, login


def test_password_hash_roundtrip():
    h = hash_password("S0me-long-passphrase!" * 10)  # > 72 bytes still verified in full
    assert verify_password("S0me-long-passphrase!" * 10, h)
    assert not verify_password("S0me-long-passphrase!" * 9, h)
    assert "S0me" not in h


def test_secret_encryption_roundtrip():
    token = "ghp_exampleexampleexampleexample1234"
    encrypted = encrypt_secret(token)
    assert token not in encrypted
    assert decrypt_secret(encrypted) == token


def test_login_success_returns_tokens(client):
    resp = client.post("/api/v1/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]})
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"] and body["refresh_token"]


def test_login_is_case_insensitive_on_email(client):
    resp = client.post("/api/v1/auth/login", json={"email": ADMIN[0].upper(), "password": ADMIN[1]})
    assert resp.status_code == 200


def test_login_wrong_password_is_rejected_and_audited(client, admin_headers):
    resp = client.post("/api/v1/auth/login", json={"email": ADMIN[0], "password": "wrong"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid email or password"
    logs = client.get("/api/v1/audit-logs?action=auth.login_failed", headers=admin_headers).json()
    assert logs["total"] == 1
    assert logs["items"][0]["outcome"] == "failure"


def test_unknown_user_gets_same_error(client):
    resp = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "whatever"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid email or password"


def test_login_rate_limited(client):
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"email": ADMIN[0], "password": "wrong"})
    resp = client.post("/api/v1/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]})
    assert resp.status_code == 429
    assert "Retry-After" in resp.headers


def test_me_requires_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_returns_profile_and_permissions(client, admin_headers):
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    assert me["email"] == ADMIN[0]
    assert me["role"] == "admin"
    assert "users:manage" in me["permissions"]
    assert "hashed_password" not in me


def test_expired_token_rejected(client):
    s = get_settings()
    token = jwt.encode(
        {
            "sub": "00000000-0000-0000-0000-000000000000",
            "type": "access",
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        s.jwt_secret_key,
        algorithm=s.jwt_algorithm,
    )
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_forged_token_rejected(client, admin_headers):
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    forged = jwt.encode(
        {"sub": me["id"], "type": "access", "exp": datetime.now(UTC) + timedelta(minutes=5)},
        "not-the-real-secret-key-but-long-enough-0000000000",
        algorithm="HS256",
    )
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_refresh_token_cannot_be_used_as_access(client):
    tokens = client.post("/api/v1/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}).json()
    headers = {"Authorization": f"Bearer {tokens['refresh_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_refresh_issues_new_access_token(client):
    tokens = client.post("/api/v1/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}).json()
    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert resp.status_code == 200
    new_headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=new_headers).status_code == 200


def test_change_password(client, admin_headers):
    resp = client.post(
        "/api/v1/auth/change-password",
        headers=admin_headers,
        json={"current_password": ADMIN[1], "new_password": "N3w-Strong-Pass!"},
    )
    assert resp.status_code == 200
    login(client, ADMIN[0], "N3w-Strong-Pass!")


def test_change_password_rejects_weak(client, admin_headers):
    resp = client.post(
        "/api/v1/auth/change-password",
        headers=admin_headers,
        json={"current_password": ADMIN[1], "new_password": "short"},
    )
    assert resp.status_code == 422
    assert "short" not in resp.text  # submitted values are never echoed back


def test_update_profile(client, admin_headers):
    resp = client.patch("/api/v1/auth/me", headers=admin_headers, json={"full_name": "Ops Lead"})
    assert resp.status_code == 200
    assert resp.json()["full_name"] == "Ops Lead"


def test_successful_logins_do_not_consume_the_failure_budget(client):
    for _ in range(8):  # more than the limit of 5
        assert client.post("/api/v1/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}).status_code == 200
