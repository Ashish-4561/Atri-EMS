from __future__ import annotations

from fastapi.testclient import TestClient

from app.models.role import RoleCode


def _auth_header(client: TestClient, email: str, password: str = "StrongPass!123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _setup_workspace(client: TestClient, create_user):
    create_user(email="sa@dhanrajjewellers.com", full_name="Super Admin", role_code=RoleCode.SUPER_ADMIN)
    sa_h = _auth_header(client, "sa@dhanrajjewellers.com")

    b1 = client.post(
        "/api/v1/branches",
        headers=sa_h,
        json={"code": "MUM-HO", "name": "Mumbai Head Office"},
    ).json()["id"]
    b2 = client.post(
        "/api/v1/branches",
        headers=sa_h,
        json={"code": "SRT-BR", "name": "Surat Branch"},
    ).json()["id"]
    d_sales = client.post(
        "/api/v1/departments",
        headers=sa_h,
        json={"code": "SALES", "name": "Bridal Sales"},
    ).json()["id"]
    desig = client.post(
        "/api/v1/designations",
        headers=sa_h,
        json={"code": "EXEC", "name": "Sales Executive"},
    ).json()["id"]

    e1 = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "EMP-01",
            "full_name": "Ananya Joshi",
            "email": "ananya@dhanrajjewellers.com",
            "branch_id": b1,
            "department_id": d_sales,
            "designation_id": desig,
        },
    ).json()["id"]
    e2 = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "EMP-02",
            "full_name": "Dev Mehta",
            "email": "dev@dhanrajjewellers.com",
            "branch_id": b1,
            "department_id": d_sales,
            "designation_id": desig,
        },
    ).json()["id"]
    e3_other_branch = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "EMP-03",
            "full_name": "Kiran Rao",
            "email": "kiran@dhanrajjewellers.com",
            "branch_id": b2,
            "department_id": d_sales,
            "designation_id": desig,
        },
    ).json()["id"]

    u1 = create_user(email="ananya@dhanrajjewellers.com", full_name="Ananya Joshi", role_code=RoleCode.EMPLOYEE)
    u2 = create_user(email="dev@dhanrajjewellers.com", full_name="Dev Mehta", role_code=RoleCode.EMPLOYEE)
    bm = create_user(email="bm@dhanrajjewellers.com", full_name="Branch Manager", role_code=RoleCode.BRANCH_MANAGER)

    client.patch(f"/api/v1/users/{u1.id}", headers=sa_h, json={"employee_id": e1})
    client.patch(f"/api/v1/users/{u2.id}", headers=sa_h, json={"employee_id": e2})
    client.patch(f"/api/v1/users/{bm.id}", headers=sa_h, json={"branch_ids": [b1]})

    return {
        "sa_h": sa_h,
        "bm_h": _auth_header(client, "bm@dhanrajjewellers.com"),
        "e1_h": _auth_header(client, "ananya@dhanrajjewellers.com"),
        "e2_h": _auth_header(client, "dev@dhanrajjewellers.com"),
        "b1": b1,
        "b2": b2,
        "d_sales": d_sales,
        "e1": e1,
        "e2": e2,
        "e3_other": e3_other_branch,
    }


def test_employee_execution_progress_rejection_resubmission_and_timeline(
    client: TestClient,
    create_user,
) -> None:
    ctx = _setup_workspace(client, create_user)

    task = client.post(
        "/api/v1/tasks",
        headers=ctx["bm_h"],
        json={
            "title": "Bridal Necklace Tray Inventory",
            "description": "Count and verify 22K bridal sets.",
            "branch_id": ctx["b1"],
            "department_id": ctx["d_sales"],
            "assigned_employee_id": ctx["e1"],
            "priority": "high",
            "start_date": "2026-12-03",
            "due_date": "2026-12-03",
        },
    ).json()
    task_id = task["id"]

    # Another employee cannot view, start, or update Ananya's task
    assert client.get(f"/api/v1/tasks/{task_id}", headers=ctx["e2_h"]).status_code == 403
    assert client.post(f"/api/v1/tasks/{task_id}/start", headers=ctx["e2_h"]).status_code == 403

    # Ananya starts task
    started = client.post(f"/api/v1/tasks/{task_id}/start", headers=ctx["e1_h"])
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"
    assert started.json()["started_at"] is not None

    # Invalid progress percentage (>100 or <0) rejected
    assert (
        client.post(
            f"/api/v1/tasks/{task_id}/progress",
            headers=ctx["e1_h"],
            json={"progress_percent": 120, "notes": "Invalid"},
        ).status_code
        == 422
    )

    # Recording 100% progress must NOT auto-approve or auto-submit
    prog = client.post(
        f"/api/v1/tasks/{task_id}/progress",
        headers=ctx["e1_h"],
        json={"progress_percent": 100, "notes": "Counted all 36 trays."},
    )
    assert prog.status_code == 200
    assert prog.json()["progress_percent"] == 100
    assert prog.json()["status"] == "in_progress"
    assert len(prog.json()["progress_updates"]) == 1

    # Ananya submits for verification
    sub1 = client.post(
        f"/api/v1/tasks/{task_id}/submit",
        headers=ctx["e1_h"],
        json={"notes": "Ready for manager verification."},
    )
    assert sub1.status_code == 200
    assert sub1.json()["status"] == "submitted_for_verification"
    assert len(sub1.json()["submissions"]) == 1
    assert sub1.json()["submissions"][0]["submission_number"] == 1

    # Employee cannot approve or reject own task
    assert (
        client.post(
            f"/api/v1/tasks/{task_id}/approve",
            headers=ctx["e1_h"],
            json={"remarks": "Self approve"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/tasks/{task_id}/reject",
            headers=ctx["e1_h"],
            json={"reason": "Self reject"},
        ).status_code
        == 403
    )

    # Manager rejects with reason
    rej = client.post(
        f"/api/v1/tasks/{task_id}/reject",
        headers=ctx["bm_h"],
        json={"reason": "Missing tag count for tray #14."},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"
    assert rej.json()["rejection_reason"] == "Missing tag count for tray #14."
    assert rej.json()["submissions"][0]["review_status"] == "rejected"

    # Ananya updates progress and resubmits
    client.post(
        f"/api/v1/tasks/{task_id}/progress",
        headers=ctx["e1_h"],
        json={"progress_percent": 100, "notes": "Added tray #14 count."},
    )
    sub2 = client.post(
        f"/api/v1/tasks/{task_id}/submit",
        headers=ctx["e1_h"],
        json={"notes": "Tray #14 verified and updated."},
    )
    assert sub2.status_code == 200
    assert sub2.json()["status"] == "submitted_for_verification"
    assert len(sub2.json()["submissions"]) == 2
    assert sub2.json()["submissions"][0]["submission_number"] == 2

    # Manager approves final submission
    app_resp = client.post(
        f"/api/v1/tasks/{task_id}/approve",
        headers=ctx["bm_h"],
        json={"remarks": "All counts verified."},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "approved"

    # Real activity timeline contains full history
    timeline = client.get(f"/api/v1/tasks/{task_id}/activities", headers=ctx["bm_h"])
    assert timeline.status_code == 200
    act_types = [entry["activity_type"] for entry in timeline.json()]
    for expected in (
        "task_created",
        "task_assigned",
        "task_started",
        "progress_updated",
        "task_submitted",
        "task_rejected",
        "note_added",
        "task_resubmitted",
        "task_approved",
    ):
        assert expected in act_types


def test_task_delegation_validation_history_and_dashboard_summary(
    client: TestClient,
    create_user,
) -> None:
    ctx = _setup_workspace(client, create_user)

    task = client.post(
        "/api/v1/tasks",
        headers=ctx["bm_h"],
        json={
            "title": "Diamond Counter Stock Check",
            "branch_id": ctx["b1"],
            "department_id": ctx["d_sales"],
            "assigned_employee_id": ctx["e1"],
            "priority": "critical",
            "start_date": "2026-12-03",
            "due_date": "2026-12-03",
        },
    ).json()
    task_id = task["id"]

    # Employee cannot delegate tasks
    assert (
        client.post(
            f"/api/v1/tasks/{task_id}/delegate",
            headers=ctx["e1_h"],
            json={"target_employee_id": ctx["e2"], "reason": "On leave"},
        ).status_code
        == 403
    )

    # Cannot delegate to employee in another branch
    assert (
        client.post(
            f"/api/v1/tasks/{task_id}/delegate",
            headers=ctx["bm_h"],
            json={"target_employee_id": ctx["e3_other"], "reason": "Branch mismatch"},
        ).status_code
        == 400
    )

    # Valid delegation to e2 in same branch & department
    deleg = client.post(
        f"/api/v1/tasks/{task_id}/delegate",
        headers=ctx["bm_h"],
        json={
            "target_employee_id": ctx["e2"],
            "reason": "Ananya assigned to bridal consultation",
            "assignment_type": "delegated",
        },
    )
    assert deleg.status_code == 200
    body = deleg.json()
    assert body["assigned_employee_id"] == ctx["e2"]
    assert body["is_delegated"] is True
    assert len(body["assignments"]) == 2
    current_assign = body["assignments"][0]
    assert current_assign["is_current"] is True
    assert current_assign["assignment_type"] == "delegated"
    assert current_assign["previous_employee_id"] == ctx["e1"]
    assert current_assign["reason"] == "Ananya assigned to bridal consultation"

    # Old assignee e1 no longer owns/sees the delegated task; e2 now sees it
    assert client.get(f"/api/v1/tasks/{task_id}", headers=ctx["e1_h"]).status_code == 403
    assert client.get(f"/api/v1/tasks/{task_id}", headers=ctx["e2_h"]).status_code == 200

    # Dashboard execution summary reflects role-scoped counts and recent activity
    emp_dash = client.get("/api/v1/dashboard/execution-summary", headers=ctx["e2_h"]).json()
    assert emp_dash["is_employee_view"] is True
    assert emp_dash["counts"]["total_active"] == 1
    assert emp_dash["counts"]["pending"] == 1

    mgr_dash = client.get("/api/v1/dashboard/execution-summary", headers=ctx["bm_h"]).json()
    assert mgr_dash["is_employee_view"] is False
    assert mgr_dash["counts"]["delegated"] == 1
    assert any(a["activity_type"] == "task_delegated" for a in mgr_dash["recent_activities"])
