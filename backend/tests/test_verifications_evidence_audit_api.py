from __future__ import annotations

from datetime import date
import io

from fastapi.testclient import TestClient

from app.models.audit_log import AuditLog
from app.models.role import RoleCode
from app.services import audit_service

PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
JPG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xd9"
WEBP_BYTES = b"RIFF\x18\x00\x00\x00WEBPvp8 "
PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


def _auth_header(client: TestClient, email: str, password: str = "StrongPass!123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _setup_workspace(client: TestClient, create_user):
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
        json={"code": "SRT-BR", "name": "Surat Branch"},
    ).json()["id"]
    d_sales = client.post(
        "/api/v1/departments",
        headers=sa_h,
        json={"code": "SALES", "name": "Bridal Sales"},
    ).json()["id"]
    d_vault = client.post(
        "/api/v1/departments",
        headers=sa_h,
        json={"code": "VAULT", "name": "Vault & Audit"},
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
            "department_id": d_sales,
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
            "department_id": d_vault,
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

    client.post(
        f"/api/v1/employees/{e1}/create-account",
        headers=sa_h,
        json={"password": "StrongPass!123", "role_code": "employee"},
    )
    client.post(
        f"/api/v1/employees/{e2}/create-account",
        headers=sa_h,
        json={"password": "StrongPass!123", "role_code": "employee"},
    )
    client.post(
        f"/api/v1/employees/{e3_srt}/create-account",
        headers=sa_h,
        json={"password": "StrongPass!123", "role_code": "employee"},
    )
    client.post(
        f"/api/v1/employees/{bm_emp}/create-account",
        headers=sa_h,
        json={"password": "StrongPass!123", "role_code": "branch_manager", "branch_ids": [b1]},
    )

    return {
        "sa_h": sa_h,
        "bm_h": _auth_header(client, "rohan.mgr@dhanrajjewellers.com"),
        "e1_h": _auth_header(client, "ananya@dhanrajjewellers.com"),
        "e2_h": _auth_header(client, "dev@dhanrajjewellers.com"),
        "e3_h": _auth_header(client, "kavita@dhanrajjewellers.com"),
        "b1": b1,
        "b2": b2,
        "d_sales": d_sales,
        "d_vault": d_vault,
        "e1": e1,
        "e2": e2,
        "e3_srt": e3_srt,
        "bm_emp": bm_emp,
    }


def test_evidence_upload_validation_security_and_download(client: TestClient, create_user) -> None:
    ctx = _setup_workspace(client, create_user)
    today = date.today().isoformat()

    task_resp = client.post(
        "/api/v1/tasks",
        headers=ctx["bm_h"],
        json={
            "title": "Locker Seal Photo Proof",
            "branch_id": ctx["b1"],
            "department_id": ctx["d_sales"],
            "assigned_employee_id": ctx["e1"],
            "priority": "high",
            "start_date": today,
            "due_date": today,
        },
    )
    assert task_resp.status_code == 201
    task_id = task_resp.json()["id"]

    # Assigned employee starts task
    assert client.post(f"/api/v1/tasks/{task_id}/start", headers=ctx["e1_h"]).status_code == 200

    # Other employee in same branch cannot upload to Ananya's task
    unauth_up = client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        headers=ctx["e2_h"],
        files={"file": ("proof.png", io.BytesIO(PNG_BYTES), "image/png")},
    )
    assert unauth_up.status_code == 403

    # Fake binary pretending to be PNG must be rejected by magic-byte check
    fake_up = client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        headers=ctx["e1_h"],
        files={"file": ("evil.png", io.BytesIO(b"#!/bin/sh\nrm -rf /\n"), "image/png")},
    )
    assert fake_up.status_code == 400

    # Disallowed extension even with PDF magic bytes must be rejected
    bad_ext = client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        headers=ctx["e1_h"],
        files={"file": ("script.exe", io.BytesIO(PDF_BYTES), "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Empty upload rejected
    empty_up = client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        headers=ctx["e1_h"],
        files={"file": ("empty.png", io.BytesIO(b""), "image/png")},
    )
    assert empty_up.status_code == 400

    # Oversized upload (> 5 MB default) rejected
    oversized_png = PNG_BYTES + (b"\x00" * (5 * 1024 * 1024 + 64))
    oversized_up = client.post(
        f"/api/v1/tasks/{task_id}/attachments",
        headers=ctx["e1_h"],
        files={"file": ("huge.png", io.BytesIO(oversized_png), "image/png")},
    )
    assert oversized_up.status_code == 400

    # Valid PNG, JPG, WEBP, PDF uploads succeed and hide server storage paths
    for fname, blob, expected_mime in (
        ("tray_photo.png", PNG_BYTES, "image/png"),
        ("vault_door.jpg", JPG_BYTES, "image/jpeg"),
        ("display.webp", WEBP_BYTES, "image/webp"),
        ("seal_report.pdf", PDF_BYTES, "application/pdf"),
    ):
        up = client.post(
            f"/api/v1/tasks/{task_id}/attachments",
            headers=ctx["e1_h"],
            files={"file": (fname, io.BytesIO(blob), expected_mime)},
        )
        assert up.status_code == 201
        data = up.json()
        assert data["original_filename"] == fname
        assert data["content_type"] == expected_mime
        assert "storage_path" not in data
        assert "stored_filename" not in data
        assert data["download_url"].startswith(f"/api/v1/attachments/{data['id']}/download")

    # Submit task -> all pending unattached evidence becomes linked to Submission #1
    sub_resp = client.post(
        f"/api/v1/tasks/{task_id}/submit",
        headers=ctx["e1_h"],
        json={"notes": "Uploaded 4 evidence proofs."},
    )
    assert sub_resp.status_code == 200
    body = sub_resp.json()
    assert len(body["submissions"]) == 1
    sub_id = body["submissions"][0]["id"]
    assert len(body["submissions"][0]["attachments"]) == 4
    first_att_id = body["submissions"][0]["attachments"][0]["id"]

    # Authorized reviewer can download attachment; another employee / outside branch gets 403
    dl_mgr = client.get(f"/api/v1/attachments/{first_att_id}/download", headers=ctx["bm_h"])
    assert dl_mgr.status_code == 200
    assert dl_mgr.content in (PNG_BYTES, JPG_BYTES, WEBP_BYTES, PDF_BYTES)

    dl_other_branch = client.get(f"/api/v1/attachments/{first_att_id}/download", headers=ctx["e3_h"])
    assert dl_other_branch.status_code == 403

    dl_other_emp = client.get(f"/api/v1/attachments/{first_att_id}/download", headers=ctx["e2_h"])
    assert dl_other_emp.status_code == 403

    # Also test direct attachment linked to explicit submission_id during task list check
    att_list = client.get(f"/api/v1/tasks/{task_id}/attachments", headers=ctx["bm_h"])
    assert att_list.status_code == 200
    assert all(a["submission_id"] == sub_id for a in att_list.json())


def test_verification_queue_history_self_approval_guard_and_preservation(
    client: TestClient, create_user
) -> None:
    ctx = _setup_workspace(client, create_user)
    today = date.today().isoformat()

    t1 = client.post(
        "/api/v1/tasks",
        headers=ctx["sa_h"],
        json={
            "title": "Diamond Bridal Case Check",
            "branch_id": ctx["b1"],
            "department_id": ctx["d_sales"],
            "assigned_employee_id": ctx["e1"],
            "priority": "critical",
            "start_date": today,
            "due_date": today,
        },
    ).json()["id"]

    t2_srt = client.post(
        "/api/v1/tasks",
        headers=ctx["sa_h"],
        json={
            "title": "Surat Gold Bar Weighment",
            "branch_id": ctx["b2"],
            "department_id": ctx["d_vault"],
            "assigned_employee_id": ctx["e3_srt"],
            "priority": "medium",
            "start_date": today,
            "due_date": today,
        },
    ).json()["id"]

    t_mgr_own = client.post(
        "/api/v1/tasks",
        headers=ctx["sa_h"],
        json={
            "title": "Branch Manager Self Task",
            "branch_id": ctx["b1"],
            "department_id": ctx["d_sales"],
            "assigned_employee_id": ctx["bm_emp"],
            "priority": "low",
            "start_date": today,
            "due_date": today,
        },
    ).json()["id"]

    # Upload evidence & submit tasks
    client.post(
        f"/api/v1/tasks/{t1}/attachments",
        headers=ctx["e1_h"],
        files={"file": ("proof1.png", io.BytesIO(PNG_BYTES), "image/png")},
    )
    client.post(f"/api/v1/tasks/{t1}/submit", headers=ctx["e1_h"], json={"notes": "First submission"})
    client.post(f"/api/v1/tasks/{t2_srt}/submit", headers=ctx["e3_h"], json={"notes": "Surat ready"})
    client.post(f"/api/v1/tasks/{t_mgr_own}/submit", headers=ctx["bm_h"], json={"notes": "BM own work"})

    # Employees cannot access Verification Queue
    assert client.get("/api/v1/verifications/queue", headers=ctx["e1_h"]).status_code == 403

    # Branch Manager sees Mumbai tasks in queue, never Surat
    q_bm = client.get("/api/v1/verifications/queue", headers=ctx["bm_h"])
    assert q_bm.status_code == 200
    bm_task_ids = {item["task_id"] for item in q_bm.json()["items"]}
    assert t1 in bm_task_ids
    assert t2_srt not in bm_task_ids

    # Super Admin filters queue by priority=critical & search
    q_crit = client.get(
        "/api/v1/verifications/queue",
        headers=ctx["sa_h"],
        params={"priority": "critical", "search": "Bridal"},
    )
    assert q_crit.status_code == 200
    assert len(q_crit.json()["items"]) == 1
    assert q_crit.json()["items"][0]["task_id"] == t1
    assert q_crit.json()["items"][0]["attachment_count"] == 1

    # Self-approval guard: even a Branch Manager cannot approve or reject their own assigned/submitted work
    self_app = client.post(
        f"/api/v1/tasks/{t_mgr_own}/approve",
        headers=ctx["bm_h"],
        json={"remarks": "Approving myself"},
    )
    assert self_app.status_code == 403
    self_rej = client.post(
        f"/api/v1/tasks/{t_mgr_own}/reject",
        headers=ctx["bm_h"],
        json={"reason": "Rejecting myself"},
    )
    assert self_rej.status_code == 403

    # Super Admin can verify BM's task cleanly
    sa_app_bm = client.post(
        f"/api/v1/tasks/{t_mgr_own}/approve",
        headers=ctx["sa_h"],
        json={"remarks": "Head office reviewed and approved."},
    )
    assert sa_app_bm.status_code == 200

    # Rejection requires mandatory non-empty reason
    assert (
        client.post(
            f"/api/v1/tasks/{t1}/reject",
            headers=ctx["bm_h"],
            json={"reason": "x"},
        ).status_code
        == 422
    )

    # BM rejects Ananya's Submission #1 -> Ananya resubmits #2 -> BM approves #2
    assert (
        client.post(
            f"/api/v1/tasks/{t1}/reject",
            headers=ctx["bm_h"],
            json={"reason": "Blur image on lower shelf seal."},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/tasks/{t1}/submit",
            headers=ctx["e1_h"],
            json={"notes": "Uploaded crisp second photo."},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/tasks/{t1}/approve",
            headers=ctx["bm_h"],
            json={"remarks": "Looks crisp and verified."},
        ).status_code
        == 200
    )

    # Archive t1 and reassign a sibling check - history MUST preserve all decisions even after archive!
    assert (
        client.post(
            f"/api/v1/tasks/{t1}/archive",
            headers=ctx["sa_h"],
            json={"is_archived": True},
        ).status_code
        == 200
    )

    hist_bm = client.get("/api/v1/verifications/history", headers=ctx["bm_h"])
    assert hist_bm.status_code == 200
    t1_history = [row for row in hist_bm.json()["items"] if row["task_id"] == t1]
    assert len(t1_history) == 2
    assert {row["review_status"] for row in t1_history} == {"rejected", "approved"}
    assert all(row["task_is_archived"] is True for row in t1_history)

    # Employee accessing /verifications/history only gets their own submissions
    hist_e1 = client.get("/api/v1/verifications/history", headers=ctx["e1_h"])
    assert hist_e1.status_code == 200
    assert {row["task_id"] for row in hist_e1.json()["items"]} == {t1}

    hist_e2 = client.get("/api/v1/verifications/history", headers=ctx["e2_h"])
    assert hist_e2.status_code == 200
    assert hist_e2.json()["total"] == 0


def test_audit_logs_coverage_redaction_immutability_and_dashboard(
    client: TestClient, db_session, create_user
) -> None:
    ctx = _setup_workspace(client, create_user)

    # Trigger role change and password reset
    e1_user_id = client.get(
        "/api/v1/users",
        headers=ctx["sa_h"],
        params={"search": "ananya@dhanrajjewellers.com"},
    ).json()["items"][0]["id"]

    role_upd = client.patch(
        f"/api/v1/users/{e1_user_id}",
        headers=ctx["sa_h"],
        json={"role_code": "department_manager"},
    )
    assert role_upd.status_code == 200

    pw_reset = client.post(
        f"/api/v1/users/{e1_user_id}/reset-password",
        headers=ctx["sa_h"],
        json={"new_password": "NewVerySecret!Password999"},
    )
    assert pw_reset.status_code == 200

    # Sanitizer unit check for nested secrets
    sanitized = audit_service.sanitize_audit_data(
        {"password": "plain", "nested": {"refresh_token": "abc", "safe_name": "Counter A"}}
    )
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["nested"]["refresh_token"] == "[REDACTED]"
    assert sanitized["nested"]["safe_name"] == "Counter A"

    # Employee is strictly forbidden from audit logs (Dev is still employee)
    assert client.get("/api/v1/audit-logs", headers=ctx["e2_h"]).status_code == 403

    # Super Admin lists audit logs and verifies events + zero raw password leak
    aud_resp = client.get("/api/v1/audit-logs", headers=ctx["sa_h"], params={"page_size": 100})
    assert aud_resp.status_code == 200
    items = aud_resp.json()["items"]
    events = {row["event_type"] for row in items}
    assert "user.login" in events
    assert "branch.created" in events
    assert "employee.created" in events
    assert "employee.account_provisioned" in events
    assert "user.role_changed" in events
    assert "user.password_reset" in events

    serialized_dump = str(items)
    assert "StrongPass!123" not in serialized_dump
    assert "NewVerySecret!Password999" not in serialized_dump

    first_id = items[0]["id"]
    single = client.get(f"/api/v1/audit-logs/{first_id}", headers=ctx["sa_h"])
    assert single.status_code == 200
    assert single.json()["id"] == first_id

    # Immutability: PATCH / PUT / DELETE are not exposed on /audit-logs
    assert client.patch(f"/api/v1/audit-logs/{first_id}", headers=ctx["sa_h"], json={}).status_code == 405
    assert client.put(f"/api/v1/audit-logs/{first_id}", headers=ctx["sa_h"], json={}).status_code == 405
    assert client.delete(f"/api/v1/audit-logs/{first_id}", headers=ctx["sa_h"]).status_code == 405

    # Dashboard execution summary returns Phase 5 verification/audit feeds appropriately
    dash_sa = client.get("/api/v1/dashboard/execution-summary", headers=ctx["sa_h"])
    assert dash_sa.status_code == 200
    assert len(dash_sa.json()["recent_audit_logs"]) >= 1

    dash_emp = client.get("/api/v1/dashboard/execution-summary", headers=ctx["e2_h"])
    assert dash_emp.status_code == 200
    assert dash_emp.json()["recent_audit_logs"] == []
    assert db_session.query(AuditLog).count() >= 1
