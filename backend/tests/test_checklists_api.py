from __future__ import annotations

from fastapi.testclient import TestClient

from app.models.role import RoleCode


def _auth_header(client: TestClient, email: str, password: str = "StrongPass!123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_checklist_templates_duplicate_prevention_and_progress(
    client: TestClient,
    create_user,
) -> None:
    create_user(email="sa@dhanrajjewellers.com", role_code=RoleCode.SUPER_ADMIN)
    sa_h = _auth_header(client, "sa@dhanrajjewellers.com")

    branch_id = client.post(
        "/api/v1/branches",
        headers=sa_h,
        json={"code": "MUM-01", "name": "Mumbai Showroom"},
    ).json()["id"]
    dept_id = client.post(
        "/api/v1/departments",
        headers=sa_h,
        json={"code": "SHOWROOM", "name": "Showroom Floor"},
    ).json()["id"]
    desig_id = client.post(
        "/api/v1/designations",
        headers=sa_h,
        json={"code": "STAFF", "name": "Floor Executive"},
    ).json()["id"]
    emp_id = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "EMP-501",
            "full_name": "Meera Nair",
            "email": "meera@dhanrajjewellers.com",
            "branch_id": branch_id,
            "department_id": dept_id,
            "designation_id": desig_id,
        },
    ).json()["id"]
    emp_user = create_user(email="meera@dhanrajjewellers.com", role_code=RoleCode.EMPLOYEE)
    client.patch(
        f"/api/v1/users/{emp_user.id}",
        headers=sa_h,
        json={"employee_id": emp_id},
    )
    emp_h = _auth_header(client, "meera@dhanrajjewellers.com")

    # Employee cannot create checklist template
    assert (
        client.post(
            "/api/v1/checklists/templates",
            headers=emp_h,
            json={"code": "OPEN-CHK", "title": "Opening Checklist"},
        ).status_code
        == 403
    )

    # Create template with 2 items and add 1 more item
    tmpl_resp = client.post(
        "/api/v1/checklists/templates",
        headers=sa_h,
        json={
            "code": "open-showroom",
            "title": "Morning Showroom Opening",
            "branch_id": branch_id,
            "department_id": dept_id,
            "items": [
                {"title": "Disarm vault alarm & inspect seals", "sort_order": 1, "is_required": True},
                {"title": "Verify display lighting & showcases", "sort_order": 2, "is_required": True},
            ],
        },
    )
    assert tmpl_resp.status_code == 201
    tmpl_id = tmpl_resp.json()["id"]
    assert tmpl_resp.json()["code"] == "OPEN-SHOWROOM"
    assert len(tmpl_resp.json()["items"]) == 2

    add_item = client.post(
        f"/api/v1/checklists/templates/{tmpl_id}/items",
        headers=sa_h,
        json={"title": "Update daily 22K/24K gold rate board", "sort_order": 3},
    )
    assert add_item.status_code == 201

    # Generate daily instance for 2026-12-03
    gen = client.post(
        "/api/v1/checklists/instances/generate",
        headers=sa_h,
        json={
            "template_id": tmpl_id,
            "branch_id": branch_id,
            "scheduled_date": "2026-12-03",
            "assigned_employee_id": emp_id,
        },
    )
    assert gen.status_code == 201
    inst = gen.json()
    inst_id = inst["id"]
    assert inst["status"] == "pending"
    assert inst["total_items"] == 3
    assert inst["completed_items"] == 0
    assert inst["progress_percent"] == 0

    # Duplicate generation for same template + branch + date is blocked with 409
    dup_gen = client.post(
        "/api/v1/checklists/instances/generate",
        headers=sa_h,
        json={
            "template_id": tmpl_id,
            "branch_id": branch_id,
            "scheduled_date": "2026-12-03",
        },
    )
    assert dup_gen.status_code == 409

    # Employee completes items progressively and status updates automatically
    item_ids = [item["id"] for item in inst["items"]]
    t1 = client.patch(
        f"/api/v1/checklists/instances/{inst_id}/items/{item_ids[0]}",
        headers=emp_h,
        json={"is_completed": True, "notes": "Seals intact"},
    )
    assert t1.status_code == 200
    assert t1.json()["status"] == "in_progress"
    assert t1.json()["completed_items"] == 1
    assert t1.json()["progress_percent"] == 33

    for remaining_id in item_ids[1:]:
        last_resp = client.patch(
            f"/api/v1/checklists/instances/{inst_id}/items/{remaining_id}",
            headers=emp_h,
            json={"is_completed": True},
        )
    assert last_resp.status_code == 200
    assert last_resp.json()["status"] == "completed"
    assert last_resp.json()["completed_items"] == 3
    assert last_resp.json()["progress_percent"] == 100
