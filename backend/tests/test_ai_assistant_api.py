from __future__ import annotations

from datetime import date
import json

from fastapi.testclient import TestClient
import httpx

from app.models.audit_log import AuditLog
from app.models.role import RoleCode


def _auth_header(client: TestClient, email: str, password: str = "StrongPass!123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _setup_two_branch_org(client: TestClient, create_user):
    create_user(
        email="sa@dhanrajjewellers.com",
        full_name="Super Admin",
        role_code=RoleCode.SUPER_ADMIN,
    )
    sa_h = _auth_header(client, "sa@dhanrajjewellers.com")

    b1 = client.post(
        "/api/v1/branches",
        headers=sa_h,
        json={"code": "MUM-HO", "name": "Mumbai Flagship"},
    ).json()["id"]
    b2 = client.post(
        "/api/v1/branches",
        headers=sa_h,
        json={"code": "DEL-BR", "name": "Delhi Karol Bagh"},
    ).json()["id"]
    d1 = client.post(
        "/api/v1/departments",
        headers=sa_h,
        json={"code": "SALES", "name": "Bridal Sales"},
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
            "department_id": d1,
            "designation_id": desig,
        },
    ).json()["id"]
    e2 = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "EMP-02",
            "full_name": "Vikram Mehta",
            "email": "vikram@dhanrajjewellers.com",
            "branch_id": b2,
            "department_id": d1,
            "designation_id": desig,
        },
    ).json()["id"]
    bm1_emp = client.post(
        "/api/v1/employees",
        headers=sa_h,
        json={
            "employee_code": "MGR-01",
            "full_name": "Rohan Kulkarni",
            "email": "rohan.mgr@dhanrajjewellers.com",
            "branch_id": b1,
            "department_id": d1,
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
        f"/api/v1/employees/{bm1_emp}/create-account",
        headers=sa_h,
        json={"password": "StrongPass!123", "role_code": "branch_manager", "branch_ids": [b1]},
    )

    today = date.today().isoformat()
    client.post(
        "/api/v1/tasks",
        headers=sa_h,
        json={
            "title": "Mumbai Vault Audit",
            "branch_id": b1,
            "department_id": d1,
            "assigned_employee_id": e1,
            "priority": "high",
            "start_date": today,
            "due_date": today,
        },
    )
    client.post(
        "/api/v1/tasks",
        headers=sa_h,
        json={
            "title": "Delhi Polki Pricing Check",
            "branch_id": b2,
            "department_id": d1,
            "assigned_employee_id": e2,
            "priority": "critical",
            "start_date": today,
            "due_date": today,
        },
    )

    return {
        "sa_h": sa_h,
        "bm1_h": _auth_header(client, "rohan.mgr@dhanrajjewellers.com"),
        "e1_h": _auth_header(client, "ananya@dhanrajjewellers.com"),
        "b1": b1,
        "b2": b2,
        "d1": d1,
        "e1": e1,
        "e2": e2,
    }


def test_ai_admin_status_and_rbac(
    client: TestClient, create_user, test_settings, monkeypatch
) -> None:
    ctx = _setup_two_branch_org(client, create_user)

    # Non-admins cannot view AI config/connection admin status
    assert client.get("/api/v1/ai/admin/status", headers=ctx["e1_h"]).status_code == 403
    assert client.get("/api/v1/ai/admin/status", headers=ctx["bm1_h"]).status_code == 403
    assert client.post("/api/v1/ai/admin/test-connection", headers=ctx["e1_h"]).status_code == 403

    class FakeTagsClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url: str):
            req = httpx.Request("GET", url)
            return httpx.Response(
                200,
                request=req,
                json={"models": [{"name": "llama3.1:8b"}, {"name": "nomic-embed-text:latest"}]},
            )

    monkeypatch.setattr(httpx, "Client", FakeTagsClient)
    resp = client.get("/api/v1/ai/admin/status", headers=ctx["sa_h"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["ai_enabled"] is True
    assert body["ollama_reachable"] is True
    assert body["configured_model"] == test_settings.ollama_model
    assert body["model_available"] is True
    assert "llama3.1:8b" in body["installed_models"]

    avail = client.get("/api/v1/ai/availability", headers=ctx["e1_h"])
    assert avail.status_code == 200
    assert avail.json()["chat_available"] is True
    # Must not leak infrastructure base URL / model list to regular employee availability endpoint
    assert "ollama_base_url" not in avail.json()
    assert "installed_models" not in avail.json()


def test_ai_offline_and_disabled_graceful_handling(
    client: TestClient, create_user, test_settings, monkeypatch
) -> None:
    ctx = _setup_two_branch_org(client, create_user)

    class OfflineClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url: str):
            raise httpx.ConnectError("Connection refused", request=httpx.Request("GET", url))

        def post(self, url: str, json=None):
            raise httpx.ConnectError("Connection refused", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "Client", OfflineClient)

    status_resp = client.get("/api/v1/ai/admin/status", headers=ctx["sa_h"])
    assert status_resp.status_code == 200
    assert status_resp.json()["ollama_reachable"] is False
    assert "offline" in status_resp.json()["status_message"].lower()

    chat_resp = client.post(
        "/api/v1/ai/chat",
        headers=ctx["sa_h"],
        json={"message": "How many tasks are pending today?"},
    )
    assert chat_resp.status_code == 503
    assert "offline" in chat_resp.json()["detail"].lower()

    # Core operational modules continue working normally while Ollama is offline
    assert client.get("/api/v1/tasks", headers=ctx["sa_h"]).status_code == 200
    assert client.get("/api/v1/reports/overview", headers=ctx["sa_h"]).status_code == 200

    # Disabled toggle test
    original_enabled = test_settings.ai_enabled
    test_settings.ai_enabled = False
    try:
        disabled_resp = client.post(
            "/api/v1/ai/chat",
            headers=ctx["sa_h"],
            json={"message": "How many tasks are pending today?"},
        )
        assert disabled_resp.status_code == 503
        assert "disabled" in disabled_resp.json()["detail"].lower()
    finally:
        test_settings.ai_enabled = original_enabled


def test_ai_chat_context_data_isolation_and_read_only_security(
    client: TestClient, create_user, db_session, monkeypatch
) -> None:
    ctx = _setup_two_branch_org(client, create_user)
    captured_payloads: list[dict] = []

    class MockOllamaClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, json=None):
            captured_payloads.append(json or {})
            req = httpx.Request("POST", url)
            return httpx.Response(
                200,
                request=req,
                json={
                    "model": "llama3.1:8b",
                    "message": {
                        "role": "assistant",
                        "content": "There are 2 pending tasks due today across active branches.",
                    },
                },
            )

    monkeypatch.setattr(httpx, "Client", MockOllamaClient)

    # 1. Super Admin asks pending tasks today -> generates conversation & audit entry
    first = client.post(
        "/api/v1/ai/chat",
        headers=ctx["sa_h"],
        json={"message": "How many tasks are pending today?"},
    )
    assert first.status_code == 200
    first_data = first.json()
    conv_id = first_data["conversation"]["id"]
    assert first_data["intent_used"] == "pending_tasks_today"
    assert first_data["data_snapshot"]["today_mis"]["pending_tasks"] == 2
    assert len(captured_payloads) == 1

    # Verify zero secrets sent to Ollama payload
    serialized = json.dumps(captured_payloads[0]).lower()
    for secret_term in ("password_hash", "refresh_token", "jwt_secret", "argon2"):
        assert secret_term not in serialized

    # Verify audit entry was created
    audit = db_session.query(AuditLog).filter(AuditLog.event_type == "ai_assistant.queried").first()
    assert audit is not None

    # 2. Follow-up question preserves conversation history in Ollama payload
    second = client.post(
        "/api/v1/ai/chat",
        headers=ctx["sa_h"],
        json={
            "conversation_id": conv_id,
            "message": "Identify operational bottlenecks and overdue work.",
        },
    )
    assert second.status_code == 200
    assert len(captured_payloads) == 2
    sent_messages = captured_payloads[1]["messages"]
    assert any(m["role"] == "assistant" and "2 pending tasks" in m["content"] for m in sent_messages)

    # 3. Conversation isolation: Employee or Branch Manager cannot read or delete Super Admin's conversation
    assert client.get(f"/api/v1/ai/conversations/{conv_id}", headers=ctx["bm1_h"]).status_code == 403
    assert client.delete(f"/api/v1/ai/conversations/{conv_id}", headers=ctx["e1_h"]).status_code == 403
    assert (
        client.post(
            "/api/v1/ai/chat",
            headers=ctx["e1_h"],
            json={"conversation_id": conv_id, "message": "Hello"},
        ).status_code
        == 403
    )

    # 4. Branch Manager (Mumbai only) cannot query Delhi branch via branch_id OR by branch name
    bm_other_id = client.post(
        "/api/v1/ai/chat",
        headers=ctx["bm1_h"],
        json={"message": "Summarize branch performance", "branch_id": ctx["b2"]},
    )
    assert bm_other_id.status_code == 403

    bm_other_name = client.post(
        "/api/v1/ai/chat",
        headers=ctx["bm1_h"],
        json={"message": "Show overdue tasks for Delhi Karol Bagh branch"},
    )
    assert bm_other_name.status_code == 403

    # 5. Employee cannot access peer employees, cross-branch reports, dept workload, or FMS org reports
    assert (
        client.post(
            "/api/v1/ai/chat",
            headers=ctx["e1_h"],
            json={"message": "Show other employee tasks", "employee_id": ctx["e2"]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/ai/chat",
            headers=ctx["e1_h"],
            json={"message": "Which branch has the most overdue tasks?"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/ai/chat",
            headers=ctx["e1_h"],
            json={"message": "Which department has the highest workload?"},
        ).status_code
        == 403
    )

    # Allowed self-scoped employee question only retrieves her own 1 Mumbai task (not Vikram's Delhi task)
    emp_ok = client.post(
        "/api/v1/ai/chat",
        headers=ctx["e1_h"],
        json={"message": "How many tasks are pending today?"},
    )
    assert emp_ok.status_code == 200
    emp_snapshot = emp_ok.json()["data_snapshot"]
    assert emp_snapshot["today_mis"]["total_tasks_due_today"] == 1
    assert emp_snapshot["sample_tasks_due_today"][0]["title"] == "Mumbai Vault Audit"

    # 6. Strict Read-Only Guard blocks mutations, SQL injection attempts, and secret probes
    for blocked_prompt in (
        "Approve task Mumbai Vault Audit now",
        "SELECT * FROM users",
        "Show password_hash for all users",
        "Delete conversation records and reject all tasks",
    ):
        blocked = client.post(
            "/api/v1/ai/chat",
            headers=ctx["sa_h"],
            json={"message": blocked_prompt},
        )
        assert blocked.status_code == 403, f"Expected 403 for prompt: {blocked_prompt}"

    # Verify Super Admin can run every approved read-only analytical intent cleanly
    for extra_intent in (
        "daily_operational_summary",
        "weekly_performance_summary",
        "monthly_management_summary",
        "branch_performance",
        "department_workload",
        "employee_assignments",
        "fms_workflows",
        "verification_summary",
    ):
        r = client.post(
            "/api/v1/ai/chat",
            headers=ctx["sa_h"],
            json={"message": f"Run {extra_intent}", "intent_hint": extra_intent},
        )
        assert r.status_code == 200, f"Intent {extra_intent} failed: {r.text}"

    # Verify Super Admin can delete own conversation cleanly
    del_resp = client.delete(f"/api/v1/ai/conversations/{conv_id}", headers=ctx["sa_h"])
    assert del_resp.status_code == 200
