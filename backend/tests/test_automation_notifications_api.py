from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.models.automation import EmailDeliveryLog, Notification, NotificationType
from app.models.role import RoleCode
from app.models.task import Task, TaskStatus
from app.services import email_service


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
    bm_emp = client.post(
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
        f"/api/v1/employees/{bm_emp}/create-account",
        headers=sa_h,
        json={"password": "StrongPass!123", "role_code": "branch_manager", "branch_ids": [b1]},
    )

    return {
        "sa_h": sa_h,
        "bm_h": _auth_header(client, "rohan.mgr@dhanrajjewellers.com"),
        "e1_h": _auth_header(client, "ananya@dhanrajjewellers.com"),
        "b1": b1,
        "d1": d1,
        "e1": e1,
        "bm_emp": bm_emp,
    }


def test_realtime_notifications_preferences_isolation_and_read_controls(
    client: TestClient, create_user, db_session, test_settings
) -> None:
    ctx = _setup_org(client, create_user)
    today = date.today().isoformat()

    # Creating an assigned task generates TASK_ASSIGNED notification & skipped_unconfigured email log (SMTP disabled by default)
    task = client.post(
        "/api/v1/tasks",
        headers=ctx["bm_h"],
        json={
            "title": "Diamond Showcase Inspection",
            "branch_id": ctx["b1"],
            "department_id": ctx["d1"],
            "assigned_employee_id": ctx["e1"],
            "priority": "high",
            "start_date": today,
            "due_date": today,
        },
    ).json()

    unread = client.get("/api/v1/notifications/unread-count", headers=ctx["e1_h"])
    assert unread.status_code == 200
    assert unread.json()["unread_count"] == 1

    e1_notifs = client.get("/api/v1/notifications", headers=ctx["e1_h"]).json()["items"]
    assert len(e1_notifs) == 1
    assert e1_notifs[0]["notification_type"] == NotificationType.TASK_ASSIGNED.value
    notif_id = e1_notifs[0]["id"]

    # Another user (Branch Manager) cannot access/mark Ananya's notification
    assert (
        client.post(f"/api/v1/notifications/{notif_id}/read", headers=ctx["bm_h"]).status_code
        == 403
    )

    # Employee marks notification as read -> unread count drops to 0
    read_resp = client.post(f"/api/v1/notifications/{notif_id}/read", headers=ctx["e1_h"])
    assert read_resp.status_code == 200
    assert read_resp.json()["is_read"] is True
    assert read_resp.json()["read_at"] is not None
    assert client.get("/api/v1/notifications/unread-count", headers=ctx["e1_h"]).json()["unread_count"] == 0

    # Submitting task notifies Branch Manager
    client.post(f"/api/v1/tasks/{task['id']}/submit", headers=ctx["e1_h"], json={"notes": "Done"})
    bm_notifs = client.get("/api/v1/notifications", headers=ctx["bm_h"]).json()["items"]
    assert any(n["notification_type"] == NotificationType.TASK_SUBMITTED.value for n in bm_notifs)

    # Mark all read works cleanly
    assert client.post("/api/v1/notifications/read-all", headers=ctx["bm_h"]).status_code == 200
    assert client.get("/api/v1/notifications/unread-count", headers=ctx["bm_h"]).json()["unread_count"] == 0

    # Preferences update & mandatory notification override check
    pref_upd = client.patch(
        "/api/v1/notifications/preferences",
        headers=ctx["e1_h"],
        json={"notify_task_events": False, "email_enabled": False},
    )
    assert pref_upd.status_code == 200
    assert pref_upd.json()["notify_task_events"] is False

    # Rejected task is mandatory -> still delivered in-app even if optional toggles are off!
    client.post(
        f"/api/v1/tasks/{task['id']}/reject",
        headers=ctx["bm_h"],
        json={"reason": "Missing serial log."},
    )
    assert client.get("/api/v1/notifications/unread-count", headers=ctx["e1_h"]).json()["unread_count"] == 1

    # Email skipped safely without rolling back task creation when SMTP unconfigured
    assert db_session.query(EmailDeliveryLog).count() >= 1
    assert email_service.is_smtp_configured(test_settings) is False


def test_automation_jobs_idempotency_reminders_escalations_and_rbac(
    client: TestClient, create_user, db_session
) -> None:
    ctx = _setup_org(client, create_user)
    today = date.today()
    yesterday = today - timedelta(days=1)

    # Employees and Branch Managers cannot view/modify global automation jobs (403)
    assert client.get("/api/v1/automation/jobs", headers=ctx["e1_h"]).status_code == 403
    assert client.get("/api/v1/automation/jobs", headers=ctx["bm_h"]).status_code == 403
    assert client.post("/api/v1/automation/jobs/task_recurrence_generator/run", headers=ctx["bm_h"]).status_code == 403

    # 1. Recurring Task Generator Job (idempotent across two consecutive runs!)
    client.post(
        "/api/v1/task-recurrences",
        headers=ctx["sa_h"],
        json={
            "title": "Daily Caratmeter Calibration",
            "branch_id": ctx["b1"],
            "department_id": ctx["d1"],
            "assigned_employee_id": ctx["e1"],
            "priority": "medium",
            "frequency": "daily",
            "interval_value": 1,
            "start_date": today.isoformat(),
        },
    )
    run1 = client.post("/api/v1/automation/jobs/task_recurrence_generator/run", headers=ctx["sa_h"])
    assert run1.status_code == 200
    assert run1.json()["status"] == "success"
    assert run1.json()["items_processed"] == 1

    run2 = client.post("/api/v1/automation/jobs/task_recurrence_generator/run", headers=ctx["sa_h"])
    assert run2.status_code == 200
    assert run2.json()["items_processed"] == 0  # No duplicates!

    # 2. Daily Checklist Generator Job (idempotent!)
    client.post(
        "/api/v1/checklists/templates",
        headers=ctx["sa_h"],
        json={
            "code": "AUTO-CL",
            "title": "Automated Morning Safety Check",
            "branch_id": ctx["b1"],
            "department_id": ctx["d1"],
            "items": [{"title": "Inspect vault CCTV", "sort_order": 1, "is_required": True}],
        },
    )
    cl_run1 = client.post("/api/v1/automation/jobs/daily_checklist_generator/run", headers=ctx["sa_h"])
    assert cl_run1.status_code == 200
    assert cl_run1.json()["items_processed"] == 1

    cl_run2 = client.post("/api/v1/automation/jobs/daily_checklist_generator/run", headers=ctx["sa_h"])
    assert cl_run2.status_code == 200
    assert cl_run2.json()["items_processed"] == 0

    # 3. Overdue task reminder + SLA Escalation without duplicating alerts or approving task
    overdue_task = client.post(
        "/api/v1/tasks",
        headers=ctx["sa_h"],
        json={
            "title": "Yesterday Safe Weighment",
            "branch_id": ctx["b1"],
            "department_id": ctx["d1"],
            "assigned_employee_id": ctx["e1"],
            "priority": "critical",
            "start_date": yesterday.isoformat(),
            "due_date": yesterday.isoformat(),
        },
    ).json()

    rem1 = client.post("/api/v1/automation/jobs/deadline_reminders/run", headers=ctx["sa_h"])
    assert rem1.status_code == 200
    assert rem1.json()["notifications_sent"] >= 1
    notif_count_after_rem1 = db_session.query(Notification).count()

    # Running reminder job again does NOT send duplicate reminder
    rem2 = client.post("/api/v1/automation/jobs/deadline_reminders/run", headers=ctx["sa_h"])
    assert rem2.status_code == 200
    assert db_session.query(Notification).count() == notif_count_after_rem1

    # Lower delay_hours to 0 on ESC-OVERDUE-TASK so it triggers immediately, then run escalation evaluator twice
    rules = client.get("/api/v1/automation/escalation-rules", headers=ctx["sa_h"]).json()
    ov_rule = next(r for r in rules if r["code"] == "ESC-OVERDUE-TASK")
    client.patch(
        f"/api/v1/automation/escalation-rules/{ov_rule['id']}",
        headers=ctx["sa_h"],
        json={"delay_hours": 0},
    )

    esc1 = client.post("/api/v1/automation/jobs/escalation_evaluator/run", headers=ctx["sa_h"])
    assert esc1.status_code == 200
    assert esc1.json()["notifications_sent"] >= 1

    # Second run produces zero duplicate escalations
    esc2 = client.post("/api/v1/automation/jobs/escalation_evaluator/run", headers=ctx["sa_h"])
    assert esc2.status_code == 200
    assert esc2.json()["notifications_sent"] == 0

    # Escalation never auto-approves tasks
    db_task = db_session.get(Task, overdue_task["id"])
    assert db_task is not None and db_task.status != TaskStatus.APPROVED.value

    # Audit log records manual runs and escalation config updates
    audits = client.get("/api/v1/audit-logs", headers=ctx["sa_h"], params={"page_size": 100}).json()["items"]
    ev_types = {a["event_type"] for a in audits}
    assert "automation_job.executed_manually" in ev_types
    assert "escalation_rule.updated" in ev_types

    # Job runs & escalation events queryable by admin / scoped manager
    runs = client.get("/api/v1/automation/runs", headers=ctx["sa_h"])
    assert runs.status_code == 200
    assert runs.json()["total"] >= 6

    bm_escs = client.get("/api/v1/automation/escalations", headers=ctx["bm_h"])
    assert bm_escs.status_code == 200
    assert bm_escs.json()["total"] >= 1

