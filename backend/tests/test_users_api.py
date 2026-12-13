from __future__ import annotations

from fastapi.testclient import TestClient

from app.models.role import RoleCode


def _auth_header(client: TestClient, email: str, password: str = "StrongPass!123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_user_management_role_assignment_and_employee_account_linking(
    client: TestClient,
    create_user,
) -> None:
    sa_user = create_user(email="sa@dhanrajjewellers.com", role_code=RoleCode.SUPER_ADMIN)
    admin_user = create_user(email="admin@dhanrajjewellers.com", role_code=RoleCode.ADMIN)
    create_user(email="emp@dhanrajjewellers.com", role_code=RoleCode.EMPLOYEE)

    sa_headers = _auth_header(client, "sa@dhanrajjewellers.com")
    admin_headers = _auth_header(client, "admin@dhanrajjewellers.com")
    emp_headers = _auth_header(client, "emp@dhanrajjewellers.com")

    # Non-admin cannot access user management
    assert client.get("/api/v1/users", headers=emp_headers).status_code == 403

    # Setup branch, department, designation
    branch_id = client.post(
        "/api/v1/branches",
        headers=sa_headers,
        json={"code": "MUM", "name": "Mumbai Main"},
    ).json()["id"]
    dept_id = client.post(
        "/api/v1/departments",
        headers=sa_headers,
        json={"code": "ACC", "name": "Accounts"},
    ).json()["id"]
    desig_id = client.post(
        "/api/v1/designations",
        headers=sa_headers,
        json={"code": "ACC-MGR", "name": "Accounts Lead", "department_id": dept_id},
    ).json()["id"]

    # Give admin scope on MUM
    client.patch(
        f"/api/v1/users/{admin_user.id}",
        headers=sa_headers,
        json={"branch_ids": [branch_id]},
    )

    # Create employee without login account
    emp_resp = client.post(
        "/api/v1/employees",
        headers=admin_headers,
        json={
            "employee_code": "EMP-101",
            "full_name": "Neha Joshi",
            "email": "neha@dhanrajjewellers.com",
            "branch_id": branch_id,
            "department_id": dept_id,
            "designation_id": desig_id,
        },
    )
    assert emp_resp.status_code == 201
    emp_id = emp_resp.json()["id"]
    assert emp_resp.json()["user_id"] is None

    # Admin cannot create an employee account with ADMIN or SUPER_ADMIN role
    escalation = client.post(
        f"/api/v1/employees/{emp_id}/create-account",
        headers=admin_headers,
        json={"password": "NehaPass!123", "role_code": "admin"},
    )
    assert escalation.status_code == 403

    # Admin creates login account with department_manager role
    acct_resp = client.post(
        f"/api/v1/employees/{emp_id}/create-account",
        headers=admin_headers,
        json={"password": "NehaPass!123", "role_code": "department_manager"},
    )
    assert acct_resp.status_code == 200
    assert acct_resp.json()["user_id"] is not None
    assert acct_resp.json()["user"]["role"]["code"] == "department_manager"

    # Creating a second account for the same employee fails with 409
    dup_acct = client.post(
        f"/api/v1/employees/{emp_id}/create-account",
        headers=sa_headers,
        json={"password": "NehaPass!123", "role_code": "employee"},
    )
    assert dup_acct.status_code == 409

    # Newly created employee account can log in
    neha_login = client.post(
        "/api/v1/auth/login",
        json={"email": "neha@dhanrajjewellers.com", "password": "NehaPass!123"},
    )
    assert neha_login.status_code == 200
    neha_user_id = neha_login.json()["user"]["id"]

    # Super Admin resets Neha's password
    reset_resp = client.post(
        f"/api/v1/users/{neha_user_id}/reset-password",
        headers=sa_headers,
        json={"new_password": "ResetPass!789"},
    )
    assert reset_resp.status_code == 200

    # Old password fails, new password succeeds
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "neha@dhanrajjewellers.com", "password": "NehaPass!123"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "neha@dhanrajjewellers.com", "password": "ResetPass!789"},
        ).status_code
        == 200
    )

    # Super Admin cannot deactivate or demote themselves
    assert (
        client.patch(
            f"/api/v1/users/{sa_user.id}",
            headers=sa_headers,
            json={"is_active": False},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/api/v1/users/{sa_user.id}",
            headers=sa_headers,
            json={"role_code": "employee"},
        ).status_code
        == 400
    )
