from __future__ import annotations

from datetime import date, timedelta
import io

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.models.role import RoleCode


def _auth_header(client: TestClient, email: str, password: str = "StrongPass!123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _seed_mis_dataset(client: TestClient, create_user):
    create_user(
        email="sa@dhanrajjewellers.com",
        full_name="Super Admin",
        role_code=RoleCode.SUPER_ADMIN,
    )
    sa_h = _auth_header(client, "sa@dhanrajjewellers.com")

    b1 = client.post(
        "/api/v1/branches",
        headers=sa_h,
        json={"code": "MUM-HO", "name": "Mumbai Head Office"},
    ).json()["id"]
    b2 = client.post(
        "/api/v1/branches",
        headers=sa_h,
        json={"code": "SRT-BR", "name": "Surat Showroom"},
    ).json()["id"]

    d_sales = client.post(
        "/api/v1/departments",
        headers=sa_h,
        json={"code": "SALES", "name": "Bridal Sales"},
    ).json()["id"]
    d_vault = client.post(
        "/api/v1/departments",
        headers=sa_h,
        json={"code": "VAULT", "name": "Vault & Hallmark"},
    ).json()["id"]

    desig = client.post(
        "/api/v1/designations",
        headers=sa_h,
        json={"code": "EXEC", "name": "Executive"},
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
            "department_id": d_vault,
            "designation_id": desig,
        },
    ).json()["id"]
    e3_srt = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "EMP-03",
            "full_name": "Kavita Shah",
            "email": "kavita@dhanrajjewellers.com",
            "branch_id": b2,
            "department_id": d_sales,
            "designation_id": desig,
        },
    ).json()["id"]
    bm_emp = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "MGR-01",
            "full_name": "Rohan Kulkarni",
            "email": "rohan.mgr@dhanrajjewellers.com",
            "branch_id": b1,
            "department_id": d_sales,
            "designation_id": desig,
        },
    ).json()["id"]
    dm_emp = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "MGR-02",
            "full_name": "Neha Varma",
            "email": "neha.dm@dhanrajjewellers.com",
            "branch_id": b1,
            "department_id": d_sales,
            "designation_id": desig,
        },
    ).json()["id"]

    for eid, rc, bids in (
        (e1, "employee", []),
        (e2, "employee", []),
        (e3_srt, "employee", []),
        (bm_emp, "branch_manager", [b1]),
        (dm_emp, "department_manager", [b1]),
    ):
        client.post(
            f"/api/v1/employees/{eid}/create-account",
            headers=sa_h,
            json={"password": "StrongPass!123", "role_code": rc, "branch_ids": bids},
        )

    e1_h = _auth_header(client, "ananya@dhanrajjewellers.com")
    e2_h = _auth_header(client, "dev@dhanrajjewellers.com")
    e3_h = _auth_header(client, "kavita@dhanrajjewellers.com")
    bm_h = _auth_header(client, "rohan.mgr@dhanrajjewellers.com")
    dm_h = _auth_header(client, "neha.dm@dhanrajjewellers.com")

    today = date.today()
    yesterday = (today - timedelta(days=1)).isoformat()
    today_str = today.isoformat()

    # Task 1 (Mumbai Bridal Sales -> e1): Rejected twice, then approved (tests repeated rejections & verification time)
    t1 = client.post(
        "/api/v1/tasks",
        headers=sa_h,
        json={
            "title": "Bridal Tray Reconciliation",
            "branch_id": b1,
            "department_id": d_sales,
            "assigned_employee_id": e1,
            "priority": "high",
            "start_date": today_str,
            "due_date": today_str,
        },
    ).json()["id"]
    client.post(f"/api/v1/tasks/{t1}/start", headers=e1_h)
    client.post(f"/api/v1/tasks/{t1}/submit", headers=e1_h, json={"notes": "Sub 1"})
    client.post(f"/api/v1/tasks/{t1}/reject", headers=bm_h, json={"reason": "Count mismatch #1"})
    client.post(f"/api/v1/tasks/{t1}/submit", headers=e1_h, json={"notes": "Sub 2"})
    client.post(f"/api/v1/tasks/{t1}/reject", headers=bm_h, json={"reason": "Count mismatch #2"})
    client.post(f"/api/v1/tasks/{t1}/submit", headers=e1_h, json={"notes": "Sub 3"})
    client.post(f"/api/v1/tasks/{t1}/approve", headers=bm_h, json={"remarks": "Verified OK"})

    # Task 2 (Mumbai Vault -> e2): Past due pending -> counts as Overdue!
    client.post(
        "/api/v1/tasks",
        headers=sa_h,
        json={
            "title": "Locker Audit Log",
            "branch_id": b1,
            "department_id": d_vault,
            "assigned_employee_id": e2,
            "priority": "critical",
            "start_date": yesterday,
            "due_date": yesterday,
        },
    )

    # Task 3 (Surat Bridal -> e3_srt): Submitted waiting verification & delegated once
    t3 = client.post(
        "/api/v1/tasks",
        headers=sa_h,
        json={
            "title": "Surat Showcase Check",
            "branch_id": b2,
            "department_id": d_sales,
            "assigned_employee_id": e3_srt,
            "priority": "medium",
            "start_date": today_str,
            "due_date": today_str,
        },
    ).json()["id"]
    client.post(f"/api/v1/tasks/{t3}/submit", headers=e3_h, json={"notes": "Surat ready"})

    # Daily checklist template + 2 instances (1 yesterday incomplete -> missed, 1 today completed -> 100%)
    tmpl = client.post(
        "/api/v1/checklists/templates",
        headers=sa_h,
        json={
            "code": "OPEN-CL",
            "title": "Showroom Opening Checklist",
            "branch_id": b1,
            "department_id": d_sales,
            "items": [{"title": "Verify biometric lock", "sort_order": 1, "is_required": True}],
        },
    ).json()["id"]
    cl_today = client.post(
        "/api/v1/checklists/instances/generate",
        headers=sa_h,
        json={
            "template_id": tmpl,
            "branch_id": b1,
            "scheduled_date": today_str,
            "assigned_employee_id": e1,
        },
    ).json()
    client.patch(
        f"/api/v1/checklists/instances/{cl_today['id']}/items/{cl_today['items'][0]['id']}",
        headers=e1_h,
        json={"is_completed": True},
    )
    client.post(
        "/api/v1/checklists/instances/generate",
        headers=sa_h,
        json={
            "template_id": tmpl,
            "branch_id": b1,
            "scheduled_date": yesterday,
            "assigned_employee_id": e1,
        },
    )

    # FMS Flow (Mumbai)
    fms_tmpls = client.get("/api/v1/fms/templates", headers=sa_h).json()["items"]
    hallmark = next(t for t in fms_tmpls if t["code"] == "HALLMARK-QC")
    client.post(
        "/api/v1/fms/flows",
        headers=bm_h,
        json={
            "template_id": hallmark["id"],
            "title": "Batch #55 Bangles Assay",
            "branch_id": b1,
            "department_id": d_sales,
            "priority": "high",
        },
    )

    return {
        "sa_h": sa_h,
        "bm_h": bm_h,
        "dm_h": dm_h,
        "e1_h": e1_h,
        "b1": b1,
        "b2": b2,
        "d_sales": d_sales,
        "d_vault": d_vault,
        "e1": e1,
        "e2": e2,
    }


def test_mis_reports_metrics_calculations_and_scoping(client: TestClient, create_user) -> None:
    ctx = _seed_mis_dataset(client, create_user)

    # 1. Super Admin Organization-Wide Overview
    ov = client.get("/api/v1/reports/overview", headers=ctx["sa_h"], params={"preset": "this_month"})
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["total_branches"] == 2
    assert ov_data["total_active_employees"] == 5
    assert ov_data["total_tasks"] >= 2
    assert ov_data["approved_tasks"] == 1
    assert ov_data["submitted_tasks"] == 1
    assert ov_data["active_fms_flows"] == 1
    assert ov_data["checklist_completion_rate"] == 50.0  # 1/2 items across today & yesterday
    assert len(ov_data["task_status_distribution"]) >= 2

    # 2. Invalid custom date range rejected with 400
    bad_range = client.get(
        "/api/v1/reports/overview",
        headers=ctx["sa_h"],
        params={"preset": "custom", "date_from": "2026-12-10", "date_to": "2026-12-01"},
    )
    assert bad_range.status_code == 400

    # 3. Task Performance Report: repeated rejections, overdue, avg verification hours
    t_rep = client.get("/api/v1/reports/tasks", headers=ctx["sa_h"])
    assert t_rep.status_code == 200
    t_sum = t_rep.json()["summary"]
    assert t_sum["tasks_created"] == 3
    assert t_sum["tasks_approved"] == 1
    assert t_sum["tasks_overdue"] == 1
    assert t_sum["repeatedly_rejected_tasks"] == 1
    assert t_sum["avg_completion_hours"] is not None
    assert t_sum["avg_verification_hours"] is not None

    # 4. Employee Performance Report + Employee RBAC restriction
    emp_rep_sa = client.get("/api/v1/reports/employees", headers=ctx["sa_h"])
    assert emp_rep_sa.status_code == 200
    assert emp_rep_sa.json()["total"] == 5

    # Employee sees ONLY personal row, and cannot query another employee_id
    emp_rep_self = client.get("/api/v1/reports/employees", headers=ctx["e1_h"])
    assert emp_rep_self.status_code == 200
    assert emp_rep_self.json()["total"] == 1
    assert emp_rep_self.json()["items"][0]["employee_id"] == ctx["e1"]

    assert (
        client.get(
            "/api/v1/reports/employees",
            headers=ctx["e1_h"],
            params={"employee_id": ctx["e2"]},
        ).status_code
        == 403
    )

    # 5. Branch Performance Report scoping (BM sees only Mumbai, DM & Employee get 403)
    br_bm = client.get("/api/v1/reports/branches", headers=ctx["bm_h"])
    assert br_bm.status_code == 200
    assert br_bm.json()["total"] == 1
    assert br_bm.json()["items"][0]["branch_id"] == ctx["b1"]
    assert br_bm.json()["items"][0]["active_fms_flows"] == 1

    assert client.get("/api/v1/reports/branches", headers=ctx["dm_h"]).status_code == 403
    assert client.get("/api/v1/reports/branches", headers=ctx["e1_h"]).status_code == 403

    # 6. Department Performance Report (DM scoped to d_sales only, Employee gets 403)
    dept_dm = client.get("/api/v1/reports/departments", headers=ctx["dm_h"])
    assert dept_dm.status_code == 200
    assert dept_dm.json()["total"] == 1
    assert dept_dm.json()["items"][0]["department_id"] == ctx["d_sales"]
    assert client.get("/api/v1/reports/departments", headers=ctx["e1_h"]).status_code == 403

    # 7. Checklist Report (1 missed occurrence from yesterday)
    cl_rep = client.get("/api/v1/reports/checklists", headers=ctx["sa_h"])
    assert cl_rep.status_code == 200
    assert cl_rep.json()["summary"]["missed_occurrences"] == 1
    assert cl_rep.json()["summary"]["completion_rate"] == 50.0

    # 8. Verification Report (reviewer activity + repeated rejection count + employee blocked)
    ver_rep = client.get("/api/v1/reports/verification", headers=ctx["bm_h"])
    assert ver_rep.status_code == 200
    assert ver_rep.json()["summary"]["approved_submissions"] == 1
    assert ver_rep.json()["summary"]["rejected_submissions"] == 2
    assert ver_rep.json()["summary"]["repeated_rejection_tasks"] == 1
    assert client.get("/api/v1/reports/verification", headers=ctx["e1_h"]).status_code == 403

    # 9. FMS Report (stage summary, template breakdown, employee blocked)
    fms_rep = client.get("/api/v1/reports/fms", headers=ctx["bm_h"])
    assert fms_rep.status_code == 200
    assert fms_rep.json()["summary"]["active_flows"] == 1
    assert len(fms_rep.json()["by_template"]) == 1
    assert client.get("/api/v1/reports/fms", headers=ctx["e1_h"]).status_code == 403


def test_mis_exports_csv_xlsx_pdf_and_scope_enforcement(client: TestClient, create_user) -> None:
    ctx = _seed_mis_dataset(client, create_user)

    # CSV export includes title, metadata, and filtered rows
    csv_resp = client.get(
        "/api/v1/reports/export",
        headers=ctx["bm_h"],
        params={"report_type": "tasks", "format": "csv", "preset": "all"},
    )
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    csv_text = csv_resp.content.decode("utf-8-sig")
    assert "Task Performance Report" in csv_text
    assert "Bridal Tray Reconciliation" in csv_text
    # Branch Manager of Mumbai must NOT export Surat tasks!
    assert "Surat Showcase Check" not in csv_text

    # XLSX export produces valid OpenPyXL workbook with report rows
    xlsx_resp = client.get(
        "/api/v1/reports/export",
        headers=ctx["sa_h"],
        params={"report_type": "branches", "format": "xlsx", "preset": "all"},
    )
    assert xlsx_resp.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx_resp.content))
    ws = wb["MIS Report"]
    sheet_values = "\n".join(
        str(cell) for row in ws.iter_rows(values_only=True) for cell in row if cell is not None
    )
    assert "Branch Performance Comparison Report" in sheet_values
    assert "Mumbai Head Office" in sheet_values
    assert "Surat Showroom" in sheet_values

    # PDF export produces valid %PDF binary document
    pdf_resp = client.get(
        "/api/v1/reports/export",
        headers=ctx["sa_h"],
        params={"report_type": "verification", "format": "pdf", "preset": "all"},
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")

    # Employee cannot export restricted reports (verification / fms / branches)
    assert (
        client.get(
            "/api/v1/reports/export",
            headers=ctx["e1_h"],
            params={"report_type": "verification", "format": "csv"},
        ).status_code
        == 403
    )
    # Employee CAN export personal checklists as CSV
    emp_cl_csv = client.get(
        "/api/v1/reports/export",
        headers=ctx["e1_h"],
        params={"report_type": "checklists", "format": "csv"},
    )
    assert emp_cl_csv.status_code == 200
