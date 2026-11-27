import pytest

from app.core.permissions import ROLE_PERMISSIONS, Permission
from app.models.enums import RoleName


def test_role_hierarchy_is_strict_superset():
    viewer, dev, admin = (ROLE_PERMISSIONS[r] for r in (RoleName.VIEWER, RoleName.DEVELOPER, RoleName.ADMIN))
    assert viewer < dev < admin
    assert Permission.USERS_MANAGE not in dev
    assert Permission.RECOVERY_APPROVE not in dev
    assert Permission.DEPLOYMENTS_WRITE not in viewer


def test_admin_can_create_and_list_users(client, admin_headers):
    resp = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={"email": "Dev@Example.com", "full_name": "Dev", "password": "Dev-Passw0rd!", "role": "developer"},
    )
    assert resp.status_code == 201
    assert resp.json()["email"] == "dev@example.com"
    page = client.get("/api/v1/users", headers=admin_headers).json()
    assert page["total"] == 2
    assert {u["role"] for u in page["items"]} == {"admin", "developer"}


def test_duplicate_email_conflict(client, admin_headers):
    body = {"email": "x@example.com", "password": "Xx-Passw0rd!", "role": "viewer"}
    assert client.post("/api/v1/users", headers=admin_headers, json=body).status_code == 201
    assert client.post("/api/v1/users", headers=admin_headers, json=body).status_code == 409


def test_weak_password_rejected(client, admin_headers):
    resp = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={"email": "w@example.com", "password": "password", "role": "viewer"},
    )
    assert resp.status_code == 422


@pytest.mark.parametrize("who", ["developer_headers", "viewer_headers"])
def test_non_admin_cannot_manage_users(client, request, who):
    headers = request.getfixturevalue(who)
    assert client.get("/api/v1/users", headers=headers).status_code == 403
    resp = client.post(
        "/api/v1/users", headers=headers, json={"email": "e@example.com", "password": "Ee-Passw0rd!", "role": "admin"}
    )
    assert resp.status_code == 403


def test_viewer_can_read_dashboard_but_not_audit(client, viewer_headers):
    assert client.get("/api/v1/dashboard/overview", headers=viewer_headers).status_code == 200
    assert client.get("/api/v1/audit-logs", headers=viewer_headers).status_code == 403


def test_cannot_remove_last_admin(client, admin_headers):
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    resp = client.patch(f"/api/v1/users/{me['id']}", headers=admin_headers, json={"role": "viewer"})
    assert resp.status_code == 409
    resp = client.patch(f"/api/v1/users/{me['id']}", headers=admin_headers, json={"is_active": False})
    assert resp.status_code == 409
    assert client.delete(f"/api/v1/users/{me['id']}", headers=admin_headers).status_code == 409


def test_deactivated_user_loses_access(client, admin_headers, viewer_headers):
    users = client.get("/api/v1/users", headers=admin_headers).json()["items"]
    viewer = next(u for u in users if u["role"] == "viewer")
    assert (
        client.patch(f"/api/v1/users/{viewer['id']}", headers=admin_headers, json={"is_active": False}).status_code
        == 200
    )
    assert client.get("/api/v1/auth/me", headers=viewer_headers).status_code == 401


def test_role_change_and_delete_are_audited(client, admin_headers, viewer_headers):
    users = client.get("/api/v1/users", headers=admin_headers).json()["items"]
    viewer = next(u for u in users if u["role"] == "viewer")
    client.patch(f"/api/v1/users/{viewer['id']}", headers=admin_headers, json={"role": "developer"})
    assert client.delete(f"/api/v1/users/{viewer['id']}", headers=admin_headers).status_code == 204
    actions = [
        a["action"] for a in client.get("/api/v1/audit-logs?action=user.", headers=admin_headers).json()["items"]
    ]
    assert "user.updated" in actions and "user.deleted" in actions


def test_unknown_user_404(client, admin_headers):
    resp = client.patch(
        "/api/v1/users/00000000-0000-0000-0000-000000000000", headers=admin_headers, json={"full_name": "x"}
    )
    assert resp.status_code == 404
