from __future__ import annotations

import io

from fastapi.testclient import TestClient

from app.models.role import RoleCode

PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"


def _auth_header(client: TestClient, email: str, password: str = "StrongPass!123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _setup_org(client: TestClient, create_user):
    create_user(
        email="sa@dhanrajjewellers.com",
        full_name="Super Admin",
        role_code=RoleCode.SUPER_ADMIN,
    )
    sa_h = _auth_header(client, "sa@dhanrajjewellers.com")

    b1 = client.post(
        "/api/v1/branches",
        headers=sa_h,
        json={"code": "MUM-HO", "name": "Mumbai HO"},
    ).json()["id"]
    b2 = client.post(
        "/api/v1/branches",
        headers=sa_h,
        json={"code": "SRT-BR", "name": "Surat Branch"},
    ).json()["id"]
    d_sales = client.post(
        "/api/v1/departments",
        headers=sa_h,
        json={"code": "REPAIR", "name": "Repair & Workshop"},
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
            "employee_code": "EMP-11",
            "full_name": "Ananya Joshi",
            "email": "ananya@dhanrajjewellers.com",
            "branch_id": b1,
            "department_id": d_sales,
            "designation_id": desig,
        },
    ).json()["id"]
    e2_srt = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "EMP-12",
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
            "employee_code": "MGR-11",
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
        f"/api/v1/employees/{e2_srt}/create-account",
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
        "e2_h": _auth_header(client, "kavita@dhanrajjewellers.com"),
        "b1": b1,
        "b2": b2,
        "d_sales": d_sales,
        "e1": e1,
        "e2_srt": e2_srt,
    }


def test_default_fms_templates_and_custom_template_creation(client: TestClient, create_user) -> None:
    ctx = _setup_org(client, create_user)

    # All 4 seeded retail jewellery flow templates must be available
    tmpls = client.get("/api/v1/fms/templates", headers=ctx["sa_h"])
    assert tmpls.status_code == 200
    codes = {t["code"] for t in tmpls.json()["items"]}
    assert {"REPAIR-FLOW", "HALLMARK-QC", "BRIDAL-ORDER", "STOCK-TRANSFER"}.issubset(codes)

    # Employees cannot create global or branch FMS templates
    assert (
        client.post(
            "/api/v1/fms/templates",
            headers=ctx["e1_h"],
            json={
                "code": "EMP-FLOW",
                "name": "Unauthorized Flow",
                "category": "general",
                "stages": [{"step_order": 1, "name": "Step 1", "sla_hours": 4}],
            },
        ).status_code
        == 403
    )

    # Branch manager creates branch-scoped custom FMS template with configurable form fields
    custom_resp = client.post(
        "/api/v1/fms/templates",
        headers=ctx["bm_h"],
        json={
            "code": "EXCHANGE-MELT",
            "name": "Old Gold Exchange & Melting Flow",
            "category": "general",
            "branch_id": ctx["b1"],
            "stages": [
                {
                    "step_order": 1,
                    "name": "Customer KYC & Caratmeter Test",
                    "owner_role_code": "employee",
                    "sla_hours": 2,
                    "requires_evidence": True,
                    "form_fields_json": [
                        {
                            "key": "purity_grade",
                            "label": "Purity Grade",
                            "field_type": "dropdown",
                            "required": True,
                            "options": ["22K", "18K", "Mixed"],
                        },
                        {
                            "key": "gross_weight",
                            "label": "Gross Weight (g)",
                            "field_type": "number",
                            "required": True,
                        },
                    ],
                },
                {
                    "step_order": 2,
                    "name": "Manager Settlement Sign-off",
                    "owner_role_code": "branch_manager",
                    "sla_hours": 4,
                    "requires_evidence": False,
                    "form_fields_json": [
                        {
                            "key": "voucher_verified",
                            "label": "Settlement Voucher Checked",
                            "field_type": "checkbox",
                            "required": True,
                        }
                    ],
                },
            ],
        },
    )
    assert custom_resp.status_code == 201
    assert len(custom_resp.json()["stages"]) == 2


def test_fms_sequential_execution_form_validation_evidence_scoping_and_audit(
    client: TestClient, create_user
) -> None:
    ctx = _setup_org(client, create_user)

    tmpls = client.get("/api/v1/fms/templates", headers=ctx["bm_h"]).json()["items"]
    repair_tmpl = next(t for t in tmpls if t["code"] == "REPAIR-FLOW")

    # Launch Repair Flow assigned to Mumbai HO & e1 on Stage 1
    flow_resp = client.post(
        "/api/v1/fms/flows",
        headers=ctx["bm_h"],
        json={
            "template_id": repair_tmpl["id"],
            "title": "Kundan Choker Clasp Repair - Mrs. Desai",
            "reference_code": "JOB-2026-089",
            "customer_or_vendor": "Mrs. Rekha Desai",
            "priority": "high",
            "branch_id": ctx["b1"],
            "department_id": ctx["d_sales"],
            "stage_assignments": {"1": ctx["e1"], "2": ctx["e1"]},
        },
    )
    assert flow_resp.status_code == 201
    flow = flow_resp.json()
    assert flow["status"] == "in_progress"
    assert flow["current_stage_order"] == 1
    stages = flow["stages"]
    assert stages[0]["status"] == "in_progress"
    assert stages[1]["status"] == "pending"

    # Other branch employee cannot view Mumbai flow
    assert client.get(f"/api/v1/fms/flows/{flow['id']}", headers=ctx["e2_h"]).status_code == 403

    # Cannot skip ahead and complete Stage #2 before Stage #1
    out_of_order = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[1]['id']}/advance",
        headers=ctx["e1_h"],
        json={"form_data": {"repair_work_done": "Early"}},
    )
    assert out_of_order.status_code == 400

    # Stage #1 cannot complete without required form fields
    missing_form = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[0]['id']}/advance",
        headers=ctx["e1_h"],
        json={"form_data": {"item_description": "Kundan Choker"}},
    )
    assert missing_form.status_code == 400

    # Stage #1 has requires_evidence=True -> cannot complete without uploaded attachment even with valid form
    missing_ev = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[0]['id']}/advance",
        headers=ctx["e1_h"],
        json={
            "form_data": {
                "item_description": "22K Kundan Choker",
                "gross_weight_gm": 48.25,
                "promised_date": "2026-12-08",
            },
            "handoff_notes": "Logged weights",
        },
    )
    assert missing_ev.status_code == 400
    assert "evidence attachment" in missing_ev.json()["detail"].lower()

    # Upload invalid fake binary -> rejected; valid PNG succeeds and hides storage path
    fake_up = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[0]['id']}/attachments",
        headers=ctx["e1_h"],
        files={"file": ("fake.png", io.BytesIO(b"not-a-png"), "image/png")},
    )
    assert fake_up.status_code == 400

    valid_up = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[0]['id']}/attachments",
        headers=ctx["e1_h"],
        files={"file": ("intake_choker.png", io.BytesIO(PNG_BYTES), "image/png")},
    )
    assert valid_up.status_code == 201
    att = valid_up.json()
    assert "storage_key" not in att
    assert att["download_url"].startswith(f"/api/v1/fms/attachments/{att['id']}/download")

    # Download works for authorized branch manager, forbidden for Surat employee
    assert client.get(att["download_url"], headers=ctx["bm_h"]).status_code == 200
    assert client.get(att["download_url"], headers=ctx["e2_h"]).status_code == 403

    # Complete Stage #1 -> advances sequentially to Stage #2
    done1 = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[0]['id']}/advance",
        headers=ctx["e1_h"],
        json={
            "form_data": {
                "item_description": "22K Kundan Choker",
                "gross_weight_gm": 48.25,
                "promised_date": "2026-12-08",
            },
            "handoff_notes": "Handed to workshop tray #4",
        },
    )
    assert done1.status_code == 200
    assert done1.json()["current_stage_order"] == 2
    assert done1.json()["stages"][0]["status"] == "completed"
    assert done1.json()["stages"][1]["status"] == "in_progress"

    # Complete Stage #2 (Workshop Repair)
    done2 = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[1]['id']}/advance",
        headers=ctx["e1_h"],
        json={
            "form_data": {"repair_work_done": "Replaced clasp hinge and re-soldered", "added_gold_weight_gm": 0.4},
            "handoff_notes": "Ready for polish & QC",
        },
    )
    assert done2.status_code == 200
    assert done2.json()["current_stage_order"] == 3

    # Stage #3 requires manager sign-off -> employee blocked with 403
    emp_stage3 = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[2]['id']}/advance",
        headers=ctx["e1_h"],
        json={"form_data": {"qc_passed": True, "final_weight_gm": 48.65}},
    )
    assert emp_stage3.status_code == 403

    # Upload QC photo & manager completes Stage #3
    client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[2]['id']}/attachments",
        headers=ctx["bm_h"],
        files={"file": ("qc_photo.png", io.BytesIO(PNG_BYTES), "image/png")},
    )
    done3 = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[2]['id']}/advance",
        headers=ctx["bm_h"],
        json={
            "form_data": {"qc_passed": True, "final_weight_gm": 48.65},
            "handoff_notes": "Polished and verified.",
        },
    )
    assert done3.status_code == 200
    assert done3.json()["current_stage_order"] == 4

    # Stage #4 completion finishes entire flow!
    done4 = client.post(
        f"/api/v1/fms/flows/{flow['id']}/stages/{stages[3]['id']}/advance",
        headers=ctx["e1_h"],
        json={
            "form_data": {"handoff_mode": "Showroom Pickup"},
            "handoff_notes": "Collected by Mrs. Desai.",
        },
    )
    assert done4.status_code == 200
    final_flow = done4.json()
    assert final_flow["status"] == "completed"
    assert final_flow["current_stage_order"] is None
    assert final_flow["progress_percent"] == 100

    # Audit logs capture all FMS operations
    audits = client.get("/api/v1/audit-logs", headers=ctx["bm_h"], params={"page_size": 100}).json()["items"]
    event_types = {a["event_type"] for a in audits}
    assert "fms_flow.started" in event_types
    assert "fms_evidence.uploaded" in event_types
    assert "fms_stage.completed" in event_types
