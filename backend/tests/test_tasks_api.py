from __future__ import annotations

from fastapi.testclient import TestClient

from app.models.role import RoleCode


def _auth_header(client: TestClient, email: str, password: str = "StrongPass!123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _setup_org(client: TestClient, sa_headers: dict[str, str]) -> dict[str, str]:
    b1 = client.post(
        "/api/v1/branches",
        headers=sa_headers,
        json={"code": "MUM-HO", "name": "Mumbai Flagship"},
    ).json()["id"]
    b2 = client.post(
        "/api/v1/branches",
        headers=sa_headers,
        json={"code": "SRT-BR", "name": "Surat Branch"},
    ).json()["id"]
    d_sales = client.post(
        "/api/v1/departments",
        headers=sa_headers,
        json={"code": "SALES", "name": "Bridal Sales"},
    ).json()["id"]
    d_inv = client.post(
        "/api/v1/departments",
        headers=sa_headers,
        json={"code": "INV", "name": "Inventory"},
    ).json()["id"]
    desig = client.post(
        "/api/v1/designations",
        headers=sa_headers,
        json={"code": "EXEC", "name": "Executive"},
    ).json()["id"]

    emp1 = client.post(
        "/api/v1/employees",
        headers=sa_headers,
        json={
            "employee_code": "EMP-01",
            "full_name": "Riya Desai",
            "email": "riya@dhanrajjewellers.com",
            "branch_id": b1,
            "department_id": d_sales,
            "designation_id": desig,
        },
    ).json()["id"]
    emp2 = client.post(
        "/api/v1/employees",
        headers=sa_headers,
        json={
            "employee_code": "EMP-02",
            "full_name": "Karan Verma",
            "email": "karan@dhanrajjewellers.com",
            "branch_id": b2,
            "department_id": d_inv,
            "designation_id": desig,
        },
    ).json()["id"]

    return {
        "b1": b1,
        "b2": b2,
        "d_sales": d_sales,
        "d_inv": d_inv,
        "desig": desig,
        "emp1": emp1,
        "emp2": emp2,
    }


def test_configurable_sessions_and_permissions(client: TestClient, create_user) -> None:
    create_user(email="sa@dhanrajjewellers.com", role_code=RoleCode.SUPER_ADMIN)
    create_user(email="emp@dhanrajjewellers.com", role_code=RoleCode.EMPLOYEE)

    sa_h = _auth_header(client, "sa@dhanrajjewellers.com")
    emp_h = _auth_header(client, "emp@dhanrajjewellers.com")

    # Seeded default sessions are present
    sessions = client.get("/api/v1/sessions", headers=emp_h)
    assert sessions.status_code == 200
    assert [s["code"] for s in sessions.json()] == ["SESSION_11_15", "SESSION_15_19", "ANYTIME"]

    # Employee cannot create sessions
    assert (
        client.post(
            "/api/v1/sessions",
            headers=emp_h,
            json={"code": "NIGHT", "name": "7 PM - 9 PM", "start_time": "19:00", "end_time": "21:00"},
        ).status_code
        == 403
    )

    # Admin/Super Admin can add & edit custom session
    created = client.post(
        "/api/v1/sessions",
        headers=sa_h,
        json={
            "code": "MORNING_OPEN",
            "name": "9 AM – 11 AM",
            "start_time": "09:00",
            "end_time": "11:00",
            "display_order": 0,
        },
    )
    assert created.status_code == 201
    sid = created.json()["id"]

    updated = client.patch(
        f"/api/v1/sessions/{sid}",
        headers=sa_h,
        json={"name": "Opening Slot (9 AM – 11 AM)", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False


def test_task_crud_validation_status_separation_and_rbac(client: TestClient, create_user) -> None:
    create_user(email="sa@dhanrajjewellers.com", role_code=RoleCode.SUPER_ADMIN)
    sa_h = _auth_header(client, "sa@dhanrajjewellers.com")
    org = _setup_org(client, sa_h)

    riya_user = create_user(email="riya@dhanrajjewellers.com", role_code=RoleCode.EMPLOYEE)
    client.patch(
        f"/api/v1/users/{riya_user.id}",
        headers=sa_h,
        json={"employee_id": org["emp1"]},
    )
    riya_h = _auth_header(client, "riya@dhanrajjewellers.com")

    bm_user = create_user(email="bm@dhanrajjewellers.com", role_code=RoleCode.BRANCH_MANAGER)
    client.patch(
        f"/api/v1/users/{bm_user.id}",
        headers=sa_h,
        json={"branch_ids": [org["b1"]]},
    )
    bm_h = _auth_header(client, "bm@dhanrajjewellers.com")

    session_id = client.get("/api/v1/sessions", headers=sa_h).json()[0]["id"]

    # Employee cannot create tasks
    assert (
        client.post(
            "/api/v1/tasks",
            headers=riya_h,
            json={
                "title": "Unauthorized",
                "branch_id": org["b1"],
                "start_date": "2026-12-03",
                "due_date": "2026-12-03",
            },
        ).status_code
        == 403
    )

    # Cross-branch employee assignment rejected
    mismatch = client.post(
        "/api/v1/tasks",
        headers=sa_h,
        json={
            "title": "Cross branch mismatch",
            "branch_id": org["b1"],
            "assigned_employee_id": org["emp2"],
            "start_date": "2026-12-03",
            "due_date": "2026-12-03",
        },
    )
    assert mismatch.status_code == 400

    # Branch manager cannot create task for unassigned branch b2
    assert (
        client.post(
            "/api/v1/tasks",
            headers=bm_h,
            json={
                "title": "Out of scope",
                "branch_id": org["b2"],
                "start_date": "2026-12-03",
                "due_date": "2026-12-03",
            },
        ).status_code
        == 403
    )

    # Branch manager creates valid task in b1 assigned to Riya
    task_resp = client.post(
        "/api/v1/tasks",
        headers=bm_h,
        json={
            "title": "Vault Diamond Tray Audit",
            "description": "Verify tray tags before noon rush.",
            "branch_id": org["b1"],
            "department_id": org["d_sales"],
            "assigned_employee_id": org["emp1"],
            "session_id": session_id,
            "priority": "high",
            "start_date": "2026-12-03",
            "due_date": "2026-12-03",
            "due_time": "14:30:00",
        },
    )
    assert task_resp.status_code == 201
    task_id = task_resp.json()["id"]
    assert task_resp.json()["status"] == "pending"
    assert len(task_resp.json()["assignments"]) == 1

    # Riya moves task to in_progress and submitted_for_verification (NOT approved!)
    assert (
        client.patch(
            f"/api/v1/tasks/{task_id}/status",
            headers=riya_h,
            json={"status": "in_progress"},
        ).json()["status"]
        == "in_progress"
    )
    # Employee attempting self-approval is rejected with 403
    assert (
        client.patch(
            f"/api/v1/tasks/{task_id}/status",
            headers=riya_h,
            json={"status": "approved"},
        ).status_code
        == 403
    )
    sub = client.patch(
        f"/api/v1/tasks/{task_id}/status",
        headers=riya_h,
        json={"status": "submitted_for_verification", "completion_notes": "All 42 trays verified."},
    )
    assert sub.status_code == 200
    assert sub.json()["status"] == "submitted_for_verification"
    assert sub.json()["submitted_at"] is not None

    # Branch manager approves separately
    approved = client.patch(
        f"/api/v1/tasks/{task_id}/status",
        headers=bm_h,
        json={"status": "approved"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["verified_at"] is not None

    # Archive & filter check
    archived = client.post(
        f"/api/v1/tasks/{task_id}/archive",
        headers=bm_h,
        json={"is_archived": True},
    )
    assert archived.status_code == 200
    assert archived.json()["is_archived"] is True
    assert client.get("/api/v1/tasks?is_archived=false", headers=bm_h).json()["total"] == 0
    assert client.get("/api/v1/tasks?is_archived=true", headers=bm_h).json()["total"] == 1


def test_recurring_tasks_generation_prevents_duplicates(client: TestClient, create_user) -> None:
    create_user(email="sa@dhanrajjewellers.com", role_code=RoleCode.SUPER_ADMIN)
    sa_h = _auth_header(client, "sa@dhanrajjewellers.com")
    org = _setup_org(client, sa_h)

    rule_resp = client.post(
        "/api/v1/task-recurrences",
        headers=sa_h,
        json={
            "title": "Daily Gold Rate Display Check",
            "branch_id": org["b1"],
            "department_id": org["d_sales"],
            "assigned_employee_id": org["emp1"],
            "priority": "critical",
            "frequency": "daily",
            "interval_value": 1,
            "start_date": "2026-12-01",
            "end_date": "2026-12-05",
        },
    )
    assert rule_resp.status_code == 201
    rule_id = rule_resp.json()["id"]

    first_gen = client.post(
        f"/api/v1/task-recurrences/{rule_id}/generate",
        headers=sa_h,
        json={"from_date": "2026-12-01", "to_date": "2026-12-03"},
    )
    assert first_gen.status_code == 200
    assert first_gen.json()["created_count"] == 3
    assert first_gen.json()["skipped_count"] == 0

    # Overlapping window must skip the existing 3 and only create Dec 4 & Dec 5
    second_gen = client.post(
        f"/api/v1/task-recurrences/{rule_id}/generate",
        headers=sa_h,
        json={"from_date": "2026-12-01", "to_date": "2026-12-05"},
    )
    assert second_gen.status_code == 200
    assert second_gen.json()["created_count"] == 2
    assert second_gen.json()["skipped_count"] == 3

    tasks_list = client.get("/api/v1/tasks", headers=sa_h).json()
    assert tasks_list["total"] == 5

    # Weekly recurrence test (Mon & Fri only)
    weekly_rule = client.post(
        "/api/v1/task-recurrences",
        headers=sa_h,
        json={
            "title": "Weekly CCTV & Safe Audit",
            "branch_id": org["b1"],
            "frequency": "weekly",
            "days_of_week": [1, 5],
            "start_date": "2026-11-30",
        },
    )
    assert weekly_rule.status_code == 201
    w_gen = client.post(
        f"/api/v1/task-recurrences/{weekly_rule.json()['id']}/generate",
        headers=sa_h,
        json={"from_date": "2026-11-30", "to_date": "2026-12-06"},
    )
    assert w_gen.status_code == 200
    assert w_gen.json()["created_count"] == 2  # Mon Nov 30 and Fri Dec 4
