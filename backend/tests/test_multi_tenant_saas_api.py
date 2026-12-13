from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient


def _register_org(
    client: TestClient,
    *,
    org_name: str,
    owner_name: str,
    email: str,
    phone: str = "+91 9820011223",
    password: str = "StrongPass!123",
) -> dict:
    resp = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": org_name,
            "owner_name": owner_name,
            "business_email": email,
            "phone_number": phone,
            "password": password,
            "confirm_password": password,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_organization_registration_validation_and_unrestricted_workspace(
    client: TestClient,
) -> None:
    # Password mismatch rejected
    mismatch = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "Acme Retail Pvt Ltd",
            "owner_name": "Aarav Shah",
            "business_email": "aarav@acmeretail.example",
            "phone_number": "+91 9820011223",
            "password": "StrongPass!123",
            "confirm_password": "DifferentPass!123",
        },
    )
    assert mismatch.status_code == 422

    # Valid registration succeeds, logs in owner as Super Admin, and seeds workspace defaults
    tokens = _register_org(
        client,
        org_name="Acme Retail Pvt Ltd",
        owner_name="Aarav Shah",
        email="Aarav@AcmeRetail.example",
    )
    assert tokens["user"]["email"] == "aarav@acmeretail.example"
    assert tokens["user"]["role"]["code"] == "super_admin"
    assert tokens["user"]["organization"]["name"] == "Acme Retail Pvt Ltd"
    assert tokens["user"]["organization"]["subscription_status"] == "active"

    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Newly registered org receives seeded sessions and unrestricted MIS / operational access
    sessions = client.get("/api/v1/sessions", headers=headers)
    assert sessions.status_code == 200
    assert len(sessions.json()) == 3

    profile = client.get("/api/v1/organization/current", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["name"] == "Acme Retail Pvt Ltd"
    assert profile.json()["user_count"] == 1

    upd = client.patch(
        "/api/v1/organization/current",
        headers=headers,
        json={"name": "Acme Retail Group"},
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Acme Retail Group"

    # Duplicate email registration is rejected cleanly
    dup = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "Another Company",
            "owner_name": "Aarav Shah",
            "business_email": "aarav@acmeretail.example",
            "phone_number": "+91 9820099999",
            "password": "StrongPass!123",
            "confirm_password": "StrongPass!123",
        },
    )
    assert dup.status_code == 409


def test_strict_multi_organization_data_isolation_and_overlapping_codes(
    client: TestClient,
) -> None:
    org_a = _register_org(
        client,
        org_name="Alpha Jewels Co",
        owner_name="Alpha Owner",
        email="owner@alpha.example",
    )
    org_b = _register_org(
        client,
        org_name="Beta Electronics Co",
        owner_name="Beta Owner",
        email="owner@beta.example",
    )

    h_a = {"Authorization": f"Bearer {org_a['access_token']}"}
    h_b = {"Authorization": f"Bearer {org_b['access_token']}"}

    # Both organizations can independently use identical business codes (HO, OPS, EXEC, EMP-01)
    b_a = client.post("/api/v1/branches", headers=h_a, json={"code": "HO", "name": "Alpha HQ"}).json()
    b_b = client.post("/api/v1/branches", headers=h_b, json={"code": "HO", "name": "Beta HQ"}).json()
    assert b_a["id"] != b_b["id"]

    d_a = client.post("/api/v1/departments", headers=h_a, json={"code": "OPS", "name": "Alpha Ops"}).json()
    d_b = client.post("/api/v1/departments", headers=h_b, json={"code": "OPS", "name": "Beta Ops"}).json()

    des_a = client.post("/api/v1/designations", headers=h_a, json={"code": "EXEC", "name": "Executive"}).json()
    des_b = client.post("/api/v1/designations", headers=h_b, json={"code": "EXEC", "name": "Executive"}).json()

    emp_a = client.post(
        "/api/v1/employees",
        headers=h_a,
        json={
            "employee_code": "EMP-01",
            "full_name": "Alpha Staff",
            "email": "staff@alpha.example",
            "branch_id": b_a["id"],
            "department_id": d_a["id"],
            "designation_id": des_a["id"],
        },
    )
    assert emp_a.status_code == 201
    emp_b = client.post(
        "/api/v1/employees",
        headers=h_b,
        json={
            "employee_code": "EMP-01",
            "full_name": "Beta Staff",
            "email": "staff@beta.example",
            "branch_id": b_b["id"],
            "department_id": d_b["id"],
            "designation_id": des_b["id"],
        },
    )
    assert emp_b.status_code == 201

    # Provision employee account in Org A and verify non-admin cannot edit org profile
    acc_a = client.post(
        f"/api/v1/employees/{emp_a.json()['id']}/create-account",
        headers=h_a,
        json={"password": "StrongPass!123", "role_code": "employee"},
    )
    assert acc_a.status_code == 200
    emp_a_login = client.post(
        "/api/v1/auth/login",
        json={"email": "staff@alpha.example", "password": "StrongPass!123"},
    ).json()
    h_emp_a = {"Authorization": f"Bearer {emp_a_login['access_token']}"}
    assert (
        client.patch("/api/v1/organization/current", headers=h_emp_a, json={"name": "Hacked"}).status_code
        == 403
    )

    today = date.today().isoformat()
    task_b = client.post(
        "/api/v1/tasks",
        headers=h_b,
        json={
            "title": "Beta Secret Inventory Count",
            "branch_id": b_b["id"],
            "department_id": d_b["id"],
            "assigned_employee_id": emp_b.json()["id"],
            "priority": "high",
            "start_date": today,
            "due_date": today,
        },
    )
    assert task_b.status_code == 201

    # Cross-organization listing isolation (Super Admin of Org A sees ONLY Org A data)
    assert [x["id"] for x in client.get("/api/v1/branches", headers=h_a).json()["items"]] == [b_a["id"]]
    assert [x["id"] for x in client.get("/api/v1/departments", headers=h_a).json()["items"]] == [d_a["id"]]
    assert [x["id"] for x in client.get("/api/v1/designations", headers=h_a).json()["items"]] == [des_a["id"]]
    assert [x["id"] for x in client.get("/api/v1/employees", headers=h_a).json()["items"]] == [
        emp_a.json()["id"]
    ]
    assert client.get("/api/v1/tasks", headers=h_a).json()["total"] == 0
    assert client.get("/api/v1/users", headers=h_a).json()["total"] == 2  # owner + emp_a only

    # Direct UUID lookup across organizations is blocked (404)
    assert client.get(f"/api/v1/branches/{b_b['id']}", headers=h_a).status_code == 404
    assert client.get(f"/api/v1/departments/{d_b['id']}", headers=h_a).status_code == 404
    assert client.get(f"/api/v1/designations/{des_b['id']}", headers=h_a).status_code == 404
    assert client.get(f"/api/v1/employees/{emp_b.json()['id']}", headers=h_a).status_code == 404
    assert client.get(f"/api/v1/tasks/{task_b.json()['id']}", headers=h_a).status_code == 404

    # Cross-organization FK reference injection on create is rejected cleanly
    cross_task = client.post(
        "/api/v1/tasks",
        headers=h_a,
        json={
            "title": "Cross Tenant Injection",
            "branch_id": b_b["id"],
            "department_id": d_a["id"],
            "priority": "medium",
            "start_date": today,
            "due_date": today,
        },
    )
    assert cross_task.status_code == 404

    # MIS Overview & Reports remain strictly tenant-isolated
    mis_a = client.get("/api/v1/reports/overview", headers=h_a).json()
    mis_b = client.get("/api/v1/reports/overview", headers=h_b).json()
    assert mis_a["total_branches"] == 1
    assert mis_a["total_tasks"] == 0
    assert mis_b["total_branches"] == 1
    assert mis_b["total_tasks"] == 1

    # Audit logs in Org A contain no Org B events
    audits_a = client.get("/api/v1/audit-logs", headers=h_a).json()["items"]
    assert all("Beta" not in item["description"] for item in audits_a)
