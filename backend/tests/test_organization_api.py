from __future__ import annotations

from fastapi.testclient import TestClient

from app.models.role import RoleCode


def _auth_header(client: TestClient, email: str, password: str = "StrongPass!123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_branch_department_designation_crud_search_filter_pagination(
    client: TestClient,
    create_user,
) -> None:
    create_user(email="sa@dhanrajjewellers.com", role_code=RoleCode.SUPER_ADMIN)
    create_user(email="emp@dhanrajjewellers.com", role_code=RoleCode.EMPLOYEE)

    sa_headers = _auth_header(client, "sa@dhanrajjewellers.com")
    emp_headers = _auth_header(client, "emp@dhanrajjewellers.com")

    # Employee cannot create branch
    forbidden = client.post(
        "/api/v1/branches",
        headers=emp_headers,
        json={"code": "HO", "name": "Head Office"},
    )
    assert forbidden.status_code == 403

    # Create 3 branches
    b1 = client.post(
        "/api/v1/branches",
        headers=sa_headers,
        json={"code": "djj-ho", "name": "Mumbai Head Office", "city": "Mumbai", "is_active": True},
    )
    assert b1.status_code == 201
    assert b1.json()["code"] == "DJJ-HO"

    b2 = client.post(
        "/api/v1/branches",
        headers=sa_headers,
        json={"code": "DJJ-SRT", "name": "Surat Showroom", "city": "Surat", "is_active": True},
    )
    assert b2.status_code == 201

    b3 = client.post(
        "/api/v1/branches",
        headers=sa_headers,
        json={"code": "DJJ-OLD", "name": "Legacy Store", "city": "Pune", "is_active": False},
    )
    assert b3.status_code == 201

    # Duplicate code rejected
    dup = client.post(
        "/api/v1/branches",
        headers=sa_headers,
        json={"code": "djj-ho", "name": "Duplicate"},
    )
    assert dup.status_code == 409

    # Search, filter & pagination
    page1 = client.get("/api/v1/branches?is_active=true&page=1&page_size=1", headers=sa_headers)
    assert page1.status_code == 200
    assert page1.json()["total"] == 2
    assert page1.json()["total_pages"] == 2
    assert len(page1.json()["items"]) == 1

    search_resp = client.get("/api/v1/branches?search=surat", headers=sa_headers)
    assert search_resp.status_code == 200
    assert search_resp.json()["total"] == 1
    assert search_resp.json()["items"][0]["code"] == "DJJ-SRT"

    # Update branch status
    patch_resp = client.patch(
        f"/api/v1/branches/{b3.json()['id']}",
        headers=sa_headers,
        json={"is_active": True, "city": "Nagpur"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["city"] == "Nagpur"
    assert patch_resp.json()["is_active"] is True

    # Departments
    dept = client.post(
        "/api/v1/departments",
        headers=sa_headers,
        json={"code": "sales", "name": "Bridal Sales"},
    )
    assert dept.status_code == 201
    dept_id = dept.json()["id"]
    assert dept.json()["code"] == "SALES"

    # Designations linked to department
    desig = client.post(
        "/api/v1/designations",
        headers=sa_headers,
        json={"code": "sr-sales", "name": "Senior Sales Executive", "department_id": dept_id},
    )
    assert desig.status_code == 201
    assert desig.json()["department"]["code"] == "SALES"

    list_desig = client.get(f"/api/v1/designations?department_id={dept_id}", headers=emp_headers)
    assert list_desig.status_code == 200
    assert list_desig.json()["total"] == 1


def test_employee_crud_and_role_scoped_visibility(
    client: TestClient,
    create_user,
) -> None:
    create_user(email="sa@dhanrajjewellers.com", role_code=RoleCode.SUPER_ADMIN)
    admin_user = create_user(email="admin@dhanrajjewellers.com", role_code=RoleCode.ADMIN)
    bm_user = create_user(email="bm@dhanrajjewellers.com", role_code=RoleCode.BRANCH_MANAGER)
    emp_user = create_user(email="kavya@dhanrajjewellers.com", role_code=RoleCode.EMPLOYEE)

    sa_headers = _auth_header(client, "sa@dhanrajjewellers.com")
    admin_headers = _auth_header(client, "admin@dhanrajjewellers.com")
    bm_headers = _auth_header(client, "bm@dhanrajjewellers.com")
    emp_headers = _auth_header(client, "kavya@dhanrajjewellers.com")

    # Setup 2 branches, 1 department, 1 designation
    b1_id = client.post(
        "/api/v1/branches",
        headers=sa_headers,
        json={"code": "BR1", "name": "Branch One"},
    ).json()["id"]
    b2_id = client.post(
        "/api/v1/branches",
        headers=sa_headers,
        json={"code": "BR2", "name": "Branch Two"},
    ).json()["id"]
    dept_id = client.post(
        "/api/v1/departments",
        headers=sa_headers,
        json={"code": "INV", "name": "Inventory"},
    ).json()["id"]
    desig_id = client.post(
        "/api/v1/designations",
        headers=sa_headers,
        json={"code": "EXEC", "name": "Executive", "department_id": dept_id},
    ).json()["id"]

    # Assign BR1 scope to admin_user and bm_user
    assert (
        client.patch(
            f"/api/v1/users/{admin_user.id}",
            headers=sa_headers,
            json={"branch_ids": [b1_id]},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/users/{bm_user.id}",
            headers=sa_headers,
            json={"branch_ids": [b1_id]},
        ).status_code
        == 200
    )

    # Create employee in BR1 and link emp_user; create another in BR2
    e1 = client.post(
        "/api/v1/employees",
        headers=bm_headers,
        json={
            "employee_code": "EMP-001",
            "full_name": "Kavya Shah",
            "email": "kavya@dhanrajjewellers.com",
            "branch_id": b1_id,
            "department_id": dept_id,
            "designation_id": desig_id,
        },
    )
    assert e1.status_code == 201
    e1_id = e1.json()["id"]

    # Link emp_user to e1
    link_resp = client.patch(
        f"/api/v1/users/{emp_user.id}",
        headers=sa_headers,
        json={"employee_id": e1_id},
    )
    assert link_resp.status_code == 200

    e2 = client.post(
        "/api/v1/employees",
        headers=sa_headers,
        json={
            "employee_code": "EMP-002",
            "full_name": "Rohan Patel",
            "email": "rohan@dhanrajjewellers.com",
            "branch_id": b2_id,
            "department_id": dept_id,
            "designation_id": desig_id,
            "reporting_manager_id": e1_id,
        },
    )
    assert e2.status_code == 201
    e2_id = e2.json()["id"]

    # Self-reporting loop rejected
    self_mgr = client.patch(
        f"/api/v1/employees/{e1_id}",
        headers=sa_headers,
        json={"reporting_manager_id": e1_id},
    )
    assert self_mgr.status_code == 400

    # Admin scoped to BR1 cannot create employee in BR2 or view BR2 employee
    cross_branch_create = client.post(
        "/api/v1/employees",
        headers=admin_headers,
        json={
            "employee_code": "EMP-003",
            "full_name": "Unauthorized Branch Staff",
            "email": "unauth@dhanrajjewellers.com",
            "branch_id": b2_id,
            "department_id": dept_id,
            "designation_id": desig_id,
        },
    )
    assert cross_branch_create.status_code == 403
    assert client.get(f"/api/v1/employees/{e2_id}", headers=admin_headers).status_code == 403

    # Employee sees only own record
    emp_list = client.get("/api/v1/employees", headers=emp_headers)
    assert emp_list.status_code == 200
    assert emp_list.json()["total"] == 1
    assert emp_list.json()["items"][0]["id"] == e1_id
    assert client.get(f"/api/v1/employees/{e2_id}", headers=emp_headers).status_code == 403
