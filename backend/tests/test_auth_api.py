from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.seed import seed_super_admin
from app.models.role import RoleCode


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_login_refresh_me_and_logout_flow(client: TestClient, create_user) -> None:
    create_user(
        email="manager@dhanrajjewellers.com",
        password="BranchPass!123",
        full_name="Aarav Mehta",
        role_code=RoleCode.BRANCH_MANAGER,
    )

    # Login with uppercase email to verify normalization
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "MANAGER@DHANRAJJEWELLERS.COM", "password": "BranchPass!123"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()
    assert tokens["token_type"] == "bearer"
    assert tokens["user"]["email"] == "manager@dhanrajjewellers.com"
    assert tokens["user"]["role"]["code"] == "branch_manager"
    assert tokens["user"]["last_login_at"] is not None

    # /me with valid access token
    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["full_name"] == "Aarav Mehta"

    # Refresh rotates token
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    rotated = refresh_resp.json()
    assert rotated["refresh_token"] != tokens["refresh_token"]

    # Reusing the old refresh token must fail
    reuse_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reuse_resp.status_code == 401

    # Logout revokes the new refresh token
    logout_resp = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": rotated["refresh_token"]},
    )
    assert logout_resp.status_code == 200

    post_logout_refresh = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": rotated["refresh_token"]},
    )
    assert post_logout_refresh.status_code == 401


def test_invalid_credentials_and_inactive_user_rejected(client: TestClient, create_user) -> None:
    create_user(email="inactive@dhanrajjewellers.com", password="Password!123", is_active=False)

    bad_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@dhanrajjewellers.com", "password": "WrongPassword"},
    )
    assert bad_pw.status_code == 401

    inactive = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@dhanrajjewellers.com", "password": "Password!123"},
    )
    assert inactive.status_code == 401


def test_unauthenticated_me_rejected(client: TestClient) -> None:
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_rbac_enforcement_on_roles_endpoint(client: TestClient, create_user) -> None:
    create_user(email="emp@dhanrajjewellers.com", password="Password!123", role_code=RoleCode.EMPLOYEE)
    create_user(email="admin@dhanrajjewellers.com", password="Password!123", role_code=RoleCode.SUPER_ADMIN)

    emp_login = client.post(
        "/api/v1/auth/login",
        json={"email": "emp@dhanrajjewellers.com", "password": "Password!123"},
    ).json()
    emp_roles_resp = client.get(
        "/api/v1/roles",
        headers={"Authorization": f"Bearer {emp_login['access_token']}"},
    )
    assert emp_roles_resp.status_code == 403

    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@dhanrajjewellers.com", "password": "Password!123"},
    ).json()
    admin_roles_resp = client.get(
        "/api/v1/roles",
        headers={"Authorization": f"Bearer {admin_login['access_token']}"},
    )
    assert admin_roles_resp.status_code == 200
    role_codes = [item["code"] for item in admin_roles_resp.json()]
    assert role_codes == [
        "super_admin",
        "admin",
        "branch_manager",
        "department_manager",
        "employee",
    ]


def test_change_password_revokes_existing_refresh_tokens(client: TestClient, create_user) -> None:
    create_user(email="staff@dhanrajjewellers.com", password="OldPassword!123")
    login_data = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@dhanrajjewellers.com", "password": "OldPassword!123"},
    ).json()

    change_resp = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {login_data['access_token']}"},
        json={
            "current_password": "OldPassword!123",
            "new_password": "NewPassword!456",
        },
    )
    assert change_resp.status_code == 200

    # Previous refresh token should now be revoked
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_data["refresh_token"]},
    )
    assert refresh_resp.status_code == 401

    # New password works
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@dhanrajjewellers.com", "password": "NewPassword!456"},
    )
    assert new_login.status_code == 200


def test_seed_super_admin_is_idempotent(db_session, test_settings: Settings) -> None:
    first = seed_super_admin(db_session, test_settings)
    second = seed_super_admin(db_session, test_settings)
    assert first.id == second.id
    assert first.role.code == RoleCode.SUPER_ADMIN.value
