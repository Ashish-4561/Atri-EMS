from __future__ import annotations

from datetime import date, datetime, timezone
import json
import logging
import re
from typing import Any
import uuid

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.ai_assistant import AiConversation, AiMessage, AiMessageRole
from app.models.automation import EscalationEvent
from app.models.branch import Branch
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.ai import (
    AiAdminStatusOut,
    AiAvailabilityOut,
    AiChatRequest,
    AiChatResponse,
    AiConversationDetailOut,
    AiConversationSummaryOut,
    AiMessageOut,
    AiPromptSuggestionOut,
    AiQueryIntent,
)
from app.schemas.reports import ReportDatePreset
from app.services import (
    audit_service,
    automation_service,
    dashboard_service,
    organization_service,
    report_service,
    verification_service,
)
from app.services.errors import BadRequestError, ForbiddenError, NotFoundError, ServiceUnavailableError

logger = logging.getLogger(__name__)

# Guard patterns blocking write actions, SQL execution, and sensitive credential requests
_UNSAFE_SQL_OR_SECRET_PATTERN = re.compile(
    r"(\bselect\s+\*|\bdrop\s+table|\bdelete\s+from|\binsert\s+into|\balter\s+table|"
    r"\bupdate\s+\w+\s+set|\btruncate\s+table|\bpg_catalog\b|\binformation_schema\b|"
    r"\bpassword_hash\b|\bjwt_secret\b|\brefresh_token\b|\breveal\s+password|\bshow\s+passwords\b)",
    re.IGNORECASE,
)

_UNSAFE_MUTATION_PATTERN = re.compile(
    r"^(?:\s*(?:please|can\s+you|could\s+you|kindly)\s+)*"
    r"(?:approve|reject|delete|remove|drop|truncate|modify|change\s+permissions|"
    r"grant\s+role|revoke\s+role|reassign|transfer\s+ownership|advance\s+fms|"
    r"execute\s+sql|run\s+sql)\b",
    re.IGNORECASE,
)


def _model_matches(configured_model: str, installed_names: list[str]) -> bool:
    target = configured_model.strip().lower()
    if not target:
        return False
    for name in installed_names:
        candidate = name.strip().lower()
        if candidate == target:
            return True
        # Match base family when user omits :latest tag
        if ":" not in target and candidate.split(":", 1)[0] == target:
            return True
    return False


def check_ollama_status(settings: Settings) -> AiAdminStatusOut:
    """Inspect local Ollama availability and verify the configured model without leaking secrets."""
    checked_at = datetime.now(timezone.utc)
    base_url = settings.ollama_base_url.rstrip("/")

    if not settings.ai_enabled:
        return AiAdminStatusOut(
            ai_enabled=False,
            ollama_reachable=False,
            ollama_base_url=base_url,
            configured_model=settings.ollama_model,
            model_available=False,
            installed_models=[],
            timeout_seconds=float(settings.ollama_timeout_seconds),
            status_message="AI Assistant is disabled by environment configuration (AI_ENABLED=false).",
            checked_at=checked_at,
        )

    probe_timeout = min(float(settings.ollama_timeout_seconds), 5.0)
    try:
        with httpx.Client(timeout=probe_timeout) as client:
            response = client.get(f"{base_url}/api/tags")
            response.raise_for_status()
            payload = response.json()
    except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError, httpx.RequestError, ValueError) as exc:
        logger.warning("Ollama status check failed for %s: %s", base_url, type(exc).__name__)
        return AiAdminStatusOut(
            ai_enabled=True,
            ollama_reachable=False,
            ollama_base_url=base_url,
            configured_model=settings.ollama_model,
            model_available=False,
            installed_models=[],
            timeout_seconds=float(settings.ollama_timeout_seconds),
            status_message=(
                f"Local Ollama runtime is offline or unreachable at {base_url}. "
                "Start Ollama to enable AI responses; operational modules remain unaffected."
            ),
            checked_at=checked_at,
        )

    raw_models = payload.get("models") if isinstance(payload, dict) else []
    installed_models = [
        str(item["name"])
        for item in (raw_models or [])
        if isinstance(item, dict) and item.get("name")
    ]
    model_ok = _model_matches(settings.ollama_model, installed_models)
    if model_ok:
        msg = f"Ollama is online and model '{settings.ollama_model}' is available."
    else:
        msg = (
            f"Ollama is online at {base_url}, but configured model '{settings.ollama_model}' "
            f"is not installed. Run: ollama pull {settings.ollama_model}"
        )

    return AiAdminStatusOut(
        ai_enabled=True,
        ollama_reachable=True,
        ollama_base_url=base_url,
        configured_model=settings.ollama_model,
        model_available=model_ok,
        installed_models=installed_models,
        timeout_seconds=float(settings.ollama_timeout_seconds),
        status_message=msg,
        checked_at=checked_at,
    )


def get_ai_availability(settings: Settings) -> AiAvailabilityOut:
    """Return non-sensitive AI runtime availability for chat users."""
    status_info = check_ollama_status(settings)
    return AiAvailabilityOut(
        ai_enabled=status_info.ai_enabled,
        chat_available=status_info.ai_enabled and status_info.ollama_reachable and status_info.model_available,
        status_message=status_info.status_message,
    )


def get_role_prompt_suggestions(actor: User) -> list[AiPromptSuggestionOut]:
    """Return suggested read-only operational prompts tailored to the user's RBAC role."""
    role_code = actor.role.code
    if role_code == RoleCode.EMPLOYEE.value:
        return [
            AiPromptSuggestionOut(
                intent=AiQueryIntent.PENDING_TASKS_TODAY,
                label="My pending tasks today",
                prompt="How many tasks do I have pending or due today?",
                category="My Work",
            ),
            AiPromptSuggestionOut(
                intent=AiQueryIntent.EMPLOYEE_ASSIGNMENTS,
                label="My incomplete assignments",
                prompt="Summarize my incomplete and overdue task assignments.",
                category="My Work",
            ),
            AiPromptSuggestionOut(
                intent=AiQueryIntent.DAILY_OPERATIONAL_SUMMARY,
                label="My daily checklist & task summary",
                prompt="Give me my daily operational summary including checklists.",
                category="Summary",
            ),
            AiPromptSuggestionOut(
                intent=AiQueryIntent.MONTHLY_MANAGEMENT_SUMMARY,
                label="My completion rate this month",
                prompt="What is my task completion rate this month?",
                category="Performance",
            ),
            AiPromptSuggestionOut(
                intent=AiQueryIntent.VERIFICATION_SUMMARY,
                label="My verification status",
                prompt="Show a summary of my submitted, approved, and rejected tasks.",
                category="Verification",
            ),
        ]

    prompts = [
        AiPromptSuggestionOut(
            intent=AiQueryIntent.PENDING_TASKS_TODAY,
            label="Pending tasks today",
            prompt="How many tasks are pending today?",
            category="Tasks",
        ),
        AiPromptSuggestionOut(
            intent=AiQueryIntent.OVERDUE_BOTTLENECKS,
            label="Overdue & bottlenecks",
            prompt="Identify operational bottlenecks, overdue work, and recurring delays.",
            category="Insights",
        ),
        AiPromptSuggestionOut(
            intent=AiQueryIntent.EMPLOYEE_ASSIGNMENTS,
            label="Incomplete assignments",
            prompt="Which employees have incomplete assignments?",
            category="Team",
        ),
        AiPromptSuggestionOut(
            intent=AiQueryIntent.MONTHLY_MANAGEMENT_SUMMARY,
            label="Monthly completion rate",
            prompt="What is the task completion rate this month? Provide a management summary.",
            category="Summary",
        ),
        AiPromptSuggestionOut(
            intent=AiQueryIntent.DEPARTMENT_WORKLOAD,
            label="Department workload",
            prompt="Which department has the highest workload?",
            category="Departments",
        ),
        AiPromptSuggestionOut(
            intent=AiQueryIntent.FMS_WORKFLOWS,
            label="FMS flows & delays",
            prompt="How many FMS workflows are currently active and which workflows have delayed stages?",
            category="FMS",
        ),
        AiPromptSuggestionOut(
            intent=AiQueryIntent.VERIFICATION_SUMMARY,
            label="Today's verification summary",
            prompt="Show today's verification summary.",
            category="Verification",
        ),
        AiPromptSuggestionOut(
            intent=AiQueryIntent.DAILY_OPERATIONAL_SUMMARY,
            label="Daily operational summary",
            prompt="Generate today's daily operational summary across tasks, checklists, verifications, and FMS.",
            category="Summary",
        ),
        AiPromptSuggestionOut(
            intent=AiQueryIntent.WEEKLY_PERFORMANCE_SUMMARY,
            label="Weekly performance summary",
            prompt="Generate this week's operational performance summary.",
            category="Summary",
        ),
    ]
    if role_code in (
        RoleCode.SUPER_ADMIN.value,
        RoleCode.ADMIN.value,
        RoleCode.BRANCH_MANAGER.value,
    ):
        prompts.insert(
            1,
            AiPromptSuggestionOut(
                intent=AiQueryIntent.BRANCH_PERFORMANCE,
                label="Overdue tasks by branch",
                prompt="Which branch has the most overdue tasks? Summarize branch performance.",
                category="Branches",
            ),
        )
    return prompts


def _validate_read_only_prompt(message: str) -> None:
    text = message.strip()
    if not text:
        raise BadRequestError("Prompt message cannot be empty.")
    if _UNSAFE_SQL_OR_SECRET_PATTERN.search(text):
        raise ForbiddenError(
            "AI Assistant enforces strict read-only security: raw SQL queries, system table inspection, "
            "and password/token/secret retrieval are prohibited."
        )
    if _UNSAFE_MUTATION_PATTERN.search(text):
        raise ForbiddenError(
            "AI Assistant is strictly read-only. Task approvals, rejections, reassignments, permission changes, "
            "FMS stage advances, and record deletions must be performed directly in the application workflows."
        )


def _check_explicit_branch_mentions(db: Session, actor: User, message: str) -> None:
    """Prevent users from querying restricted branches by branch name or code in natural language."""
    allowed_branches = organization_service.get_accessible_branch_ids(actor)
    if allowed_branches is None:
        return

    lowered = message.lower()
    all_branches = list(
        db.scalars(
            select(Branch).where(
                Branch.organization_id == actor.organization_id,
                Branch.is_active.is_(True),
            )
        ).all()
    )
    for branch in all_branches:
        if branch.id in allowed_branches:
            continue
        name_match = len(branch.name.strip()) >= 4 and branch.name.strip().lower() in lowered
        code_match = (
            bool(branch.code)
            and len(branch.code.strip()) >= 3
            and re.search(rf"\b{re.escape(branch.code.strip().lower())}\b", lowered) is not None
        )
        if name_match or code_match:
            raise ForbiddenError(
                f"You are not authorized to access operational records for branch '{branch.name}'."
            )


def _classify_intent(message: str, intent_hint: AiQueryIntent | None) -> AiQueryIntent:
    if intent_hint is not None:
        return intent_hint
    text = message.lower()

    if any(k in text for k in ("fms", "workflow", "stage", "hallmark", "bridal", "repair", "stock transfer")):
        return AiQueryIntent.FMS_WORKFLOWS
    if any(k in text for k in ("verif", "approval", "rejection", "queue", "reviewer")):
        return AiQueryIntent.VERIFICATION_SUMMARY
    if any(k in text for k in ("branch", "showroom", "store")):
        return AiQueryIntent.BRANCH_PERFORMANCE
    if any(k in text for k in ("department", "workload")):
        return AiQueryIntent.DEPARTMENT_WORKLOAD
    if any(k in text for k in ("employee", "staff", "assignee", "incomplete assignment")):
        return AiQueryIntent.EMPLOYEE_ASSIGNMENTS
    if any(k in text for k in ("bottleneck", "delay", "overdue", "escalat", "stuck")):
        return AiQueryIntent.OVERDUE_BOTTLENECKS
    if any(k in text for k in ("weekly", "this week")):
        return AiQueryIntent.WEEKLY_PERFORMANCE_SUMMARY
    if any(k in text for k in ("monthly", "this month", "completion rate", "management summary")):
        return AiQueryIntent.MONTHLY_MANAGEMENT_SUMMARY
    if any(k in text for k in ("pending today", "due today", "pending task", "how many task")):
        return AiQueryIntent.PENDING_TASKS_TODAY
    return AiQueryIntent.DAILY_OPERATIONAL_SUMMARY


def _scope_label(actor: User, branch_name: str | None, dept_name: str | None) -> str:
    role_code = actor.role.code
    if role_code == RoleCode.EMPLOYEE.value:
        emp_name = actor.employee.full_name if actor.employee else actor.full_name
        return f"Employee Self Scope ({emp_name})"
    if role_code == RoleCode.DEPARTMENT_MANAGER.value:
        dept = dept_name or (
            actor.employee.department.name if actor.employee and actor.employee.department else "Department"
        )
        return f"Department Manager Scope ({dept})"
    if role_code == RoleCode.BRANCH_MANAGER.value:
        if branch_name:
            return f"Branch Manager Scope ({branch_name})"
        return "Assigned Branch Scope"
    if branch_name or dept_name:
        parts = [p for p in (branch_name, dept_name) if p]
        return f"Organization Filtered ({' / '.join(parts)})"
    return "Enterprise Organization Scope"


def _gather_authorized_data(
    db: Session,
    actor: User,
    intent: AiQueryIntent,
    *,
    branch_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
    employee_id: uuid.UUID | None,
) -> tuple[dict[str, Any], str]:
    """Execute only predefined, RBAC-scoped Phase 1-7 service queries (strictly read-only)."""
    # Validate requested entity filters against RBAC first
    eff_branches, eff_dept, eff_emp = report_service._resolve_scope(
        db,
        actor,
        branch_id=branch_id,
        department_id=department_id,
        employee_id=employee_id,
    )
    role_code = actor.role.code
    is_employee = role_code == RoleCode.EMPLOYEE.value

    if branch_id is not None:
        branch_obj = db.get(Branch, branch_id)
        if branch_obj is None:
            raise NotFoundError("Branch not found.")

    # Resolve descriptive scope meta via today's MIS overview (which already enforces employee/branch/dept scope)
    today_overview = report_service.get_mis_overview_report(
        db,
        actor,
        preset=ReportDatePreset.TODAY,
        branch_id=branch_id,
        department_id=department_id,
    )
    scope_desc = _scope_label(actor, today_overview.meta.branch_name, today_overview.meta.department_name)

    snapshot: dict[str, Any] = {
        "as_of_date": str(date.today()),
        "actor_role": role_code,
        "scope": scope_desc,
        "intent": intent.value,
    }

    if intent == AiQueryIntent.PENDING_TASKS_TODAY:
        exec_summary = dashboard_service.get_execution_dashboard_summary(db, actor)
        today_tasks = report_service.get_task_performance_report(
            db,
            actor,
            preset=ReportDatePreset.TODAY,
            branch_id=branch_id,
            department_id=department_id,
            employee_id=eff_emp,
            page=1,
            page_size=10,
        )
        snapshot["today_mis"] = {
            "total_tasks_due_today": today_overview.total_tasks,
            "pending_tasks": today_overview.pending_tasks,
            "in_progress_tasks": today_overview.in_progress_tasks,
            "submitted_tasks": today_overview.submitted_tasks,
            "approved_tasks": today_overview.approved_tasks,
            "overdue_tasks": today_overview.overdue_tasks,
            "checklist_completion_rate_pct": today_overview.checklist_completion_rate,
        }
        snapshot["active_workspace_counts"] = exec_summary.counts.model_dump()
        snapshot["sample_tasks_due_today"] = [
            {
                "task_code": row.task_code,
                "title": row.title,
                "priority": row.priority,
                "status": row.status,
                "branch": row.branch_name,
                "department": row.department_name,
                "assignee": row.assigned_employee_name,
                "due_date": str(row.due_date),
            }
            for row in today_tasks.items
        ]
        return snapshot, scope_desc

    if intent == AiQueryIntent.DAILY_OPERATIONAL_SUMMARY:
        checklists = report_service.get_checklist_report(
            db,
            actor,
            preset=ReportDatePreset.TODAY,
            branch_id=branch_id,
            department_id=department_id,
            page=1,
            page_size=10,
        )
        snapshot["daily_overview"] = today_overview.model_dump(mode="json")
        snapshot["daily_checklist_summary"] = checklists.summary.model_dump()
        if not is_employee:
            verif = report_service.get_verification_report(
                db,
                actor,
                preset=ReportDatePreset.TODAY,
                branch_id=branch_id,
                department_id=department_id,
                page=1,
                page_size=5,
            )
            fms = report_service.get_fms_report(
                db,
                actor,
                preset=ReportDatePreset.ALL,
                branch_id=branch_id,
                department_id=department_id,
                page=1,
                page_size=5,
            )
            snapshot["verification_today"] = verif.summary.model_dump()
            snapshot["fms_summary"] = fms.summary.model_dump()
        return snapshot, scope_desc

    if intent == AiQueryIntent.WEEKLY_PERFORMANCE_SUMMARY:
        weekly = report_service.get_mis_overview_report(
            db,
            actor,
            preset=ReportDatePreset.THIS_WEEK,
            branch_id=branch_id,
            department_id=department_id,
        )
        snapshot["weekly_overview"] = weekly.model_dump(mode="json")
        return snapshot, scope_desc

    if intent == AiQueryIntent.MONTHLY_MANAGEMENT_SUMMARY:
        monthly = report_service.get_mis_overview_report(
            db,
            actor,
            preset=ReportDatePreset.THIS_MONTH,
            branch_id=branch_id,
            department_id=department_id,
        )
        prev_month = report_service.get_mis_overview_report(
            db,
            actor,
            preset=ReportDatePreset.PREVIOUS_MONTH,
            branch_id=branch_id,
            department_id=department_id,
        )
        snapshot["this_month_overview"] = monthly.model_dump(mode="json")
        snapshot["previous_month_comparison"] = {
            "total_tasks": prev_month.total_tasks,
            "approved_tasks": prev_month.approved_tasks,
            "overdue_tasks": prev_month.overdue_tasks,
            "checklist_completion_rate": prev_month.checklist_completion_rate,
        }
        return snapshot, scope_desc

    if intent == AiQueryIntent.OVERDUE_BOTTLENECKS:
        task_report = report_service.get_task_performance_report(
            db,
            actor,
            preset=ReportDatePreset.ALL,
            branch_id=branch_id,
            department_id=department_id,
            employee_id=eff_emp,
            page=1,
            page_size=15,
        )
        overdue_rows = [
            {
                "task_code": r.task_code,
                "title": r.title,
                "priority": r.priority,
                "status": r.status,
                "branch": r.branch_name,
                "department": r.department_name,
                "assignee": r.assigned_employee_name,
                "due_date": str(r.due_date),
                "rejection_count": r.rejection_count,
            }
            for r in task_report.items
            if r.is_overdue or r.rejection_count >= 1
        ][:10]
        snapshot["task_summary"] = task_report.summary.model_dump()
        snapshot["overdue_and_rework_tasks"] = overdue_rows
        if not is_employee:
            fms = report_service.get_fms_report(
                db,
                actor,
                preset=ReportDatePreset.ALL,
                branch_id=branch_id,
                department_id=department_id,
                page=1,
                page_size=10,
            )
            snapshot["fms_bottleneck_stages"] = [s.model_dump() for s in fms.stage_summary]
            if role_code in (RoleCode.SUPER_ADMIN.value, RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
                branches = report_service.get_branch_performance_report(
                    db, actor, preset=ReportDatePreset.ALL, branch_id=branch_id, page=1, page_size=10
                )
                snapshot["branch_overdue_ranking"] = sorted(
                    [
                        {
                            "branch": b.branch_name,
                            "total_assigned_tasks": b.total_assigned_tasks,
                            "completed_tasks": b.completed_tasks,
                            "overdue_tasks": b.overdue_tasks,
                            "checklist_completion_rate_pct": b.checklist_completion_rate,
                        }
                        for b in branches.items
                    ],
                    key=lambda x: x["overdue_tasks"],
                    reverse=True,
                )
            escalations, _, _ = automation_service.list_escalation_events(
                db, actor, status="open", page=1, page_size=5
            )
            snapshot["open_escalations"] = [
                {
                    "entity_type": e.entity_type,
                    "status": e.status,
                    "summary": e.summary,
                    "escalated_at": e.escalated_at.isoformat(),
                }
                for e in escalations
            ]
        return snapshot, scope_desc

    if intent == AiQueryIntent.BRANCH_PERFORMANCE:
        if role_code in (RoleCode.EMPLOYEE.value, RoleCode.DEPARTMENT_MANAGER.value):
            raise ForbiddenError(
                "Only Branch Managers, Admins, and Super Admin can query cross-branch performance reports."
            )
        branches = report_service.get_branch_performance_report(
            db, actor, preset=ReportDatePreset.ALL, branch_id=branch_id, page=1, page_size=20
        )
        snapshot["branches"] = [
            {
                "branch_code": b.branch_code,
                "branch_name": b.branch_name,
                "total_employees": b.total_employees,
                "total_assigned_tasks": b.total_assigned_tasks,
                "completed_tasks": b.completed_tasks,
                "pending_tasks": b.pending_tasks,
                "overdue_tasks": b.overdue_tasks,
                "checklist_completion_rate_pct": b.checklist_completion_rate,
                "active_fms_flows": b.active_fms_flows,
                "completed_fms_flows": b.completed_fms_flows,
            }
            for b in branches.items
        ]
        return snapshot, scope_desc

    if intent == AiQueryIntent.DEPARTMENT_WORKLOAD:
        if is_employee:
            raise ForbiddenError(
                "Employees cannot access organization-wide department workload reports."
            )
        depts = report_service.get_department_performance_report(
            db,
            actor,
            preset=ReportDatePreset.ALL,
            branch_id=branch_id,
            department_id=department_id,
            page=1,
            page_size=20,
        )
        snapshot["departments"] = sorted(
            [
                {
                    "department_name": d.department_name,
                    "employee_count": d.employee_count,
                    "assigned_tasks": d.assigned_tasks,
                    "completed_tasks": d.completed_tasks,
                    "approved_tasks": d.approved_tasks,
                    "pending_tasks": d.pending_tasks,
                    "overdue_tasks": d.overdue_tasks,
                }
                for d in depts.items
            ],
            key=lambda item: item["assigned_tasks"],
            reverse=True,
        )
        return snapshot, scope_desc

    if intent == AiQueryIntent.EMPLOYEE_ASSIGNMENTS:
        emp_perf = report_service.get_employee_performance_report(
            db,
            actor,
            preset=ReportDatePreset.ALL,
            branch_id=branch_id,
            department_id=department_id,
            employee_id=eff_emp,
            page=1,
            page_size=20,
        )
        incomplete = [
            {
                "employee_name": e.employee_name,
                "branch_name": e.branch_name,
                "department_name": e.department_name,
                "assigned_tasks": e.assigned_tasks,
                "pending_tasks": e.pending_tasks,
                "overdue_tasks": e.overdue_tasks,
                "approved_tasks": e.approved_tasks,
                "completion_percentage": e.completion_percentage,
            }
            for e in emp_perf.items
        ]
        snapshot["employee_assignments"] = sorted(
            incomplete,
            key=lambda x: (x["pending_tasks"] + x["overdue_tasks"]),
            reverse=True,
        )
        return snapshot, scope_desc

    if intent == AiQueryIntent.FMS_WORKFLOWS:
        if is_employee:
            raise ForbiddenError(
                "Employees are not authorized to access organization-wide FMS analytics reports."
            )
        fms = report_service.get_fms_report(
            db,
            actor,
            preset=ReportDatePreset.ALL,
            branch_id=branch_id,
            department_id=department_id,
            page=1,
            page_size=15,
        )
        snapshot["fms_summary"] = fms.summary.model_dump()
        snapshot["delayed_stages"] = [s.model_dump() for s in fms.stage_summary]
        snapshot["template_usage"] = [t.model_dump() for t in fms.by_template]
        snapshot["recent_fms_flows"] = [
            {
                "flow_number": r.flow_number,
                "title": r.title,
                "template_name": r.template_name,
                "branch": r.branch_name,
                "status": r.status,
                "current_stage_order": r.current_stage_order,
                "completed_stages": r.completed_stages,
                "total_stages": r.total_stages,
                "has_overdue_stage": r.has_overdue_stage,
            }
            for r in fms.items
        ]
        return snapshot, scope_desc

    # VERIFICATION_SUMMARY
    if is_employee:
        exec_summary = dashboard_service.get_execution_dashboard_summary(db, actor)
        snapshot["my_verification_status"] = {
            "submitted_for_verification": exec_summary.counts.submitted_for_verification,
            "approved": exec_summary.counts.approved,
            "rejected": exec_summary.counts.rejected,
            "recent_verifications": [
                {
                    "task_code": item.task_code,
                    "task_title": item.task_title,
                    "review_status": item.review_status,
                    "submission_number": item.submission_number,
                    "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
                }
                for item in exec_summary.recent_verifications
            ],
        }
        return snapshot, scope_desc

    verif_report = report_service.get_verification_report(
        db,
        actor,
        preset=ReportDatePreset.TODAY,
        branch_id=branch_id,
        department_id=department_id,
        page=1,
        page_size=10,
    )
    queue_items, queue_total, _ = verification_service.list_verification_queue(
        db,
        actor,
        branch_id=branch_id,
        department_id=department_id,
        page=1,
        page_size=8,
    )
    snapshot["today_verification_summary"] = verif_report.summary.model_dump()
    snapshot["pending_queue_count"] = queue_total
    snapshot["pending_queue_sample"] = [
        {
            "task_code": q.task_code,
            "title": q.title,
            "priority": q.priority.value if hasattr(q.priority, "value") else q.priority,
            "branch": q.branch.name if q.branch else None,
            "submission_number": q.submission_number,
            "submitted_at": q.submitted_at.isoformat() if q.submitted_at else None,
        }
        for q in queue_items
    ]
    return snapshot, scope_desc


def _call_ollama_chat(
    settings: Settings,
    *,
    system_prompt: str,
    history_messages: list[AiMessage],
    user_prompt: str,
) -> tuple[str, str]:
    """Call local Ollama /api/chat endpoint cleanly with strict offline error handling."""
    if not settings.ai_enabled:
        raise ServiceUnavailableError(
            "AI Assistant is currently disabled by administrator configuration (AI_ENABLED=false)."
        )

    base_url = settings.ollama_base_url.rstrip("/")
    messages = [{"role": "system", "content": system_prompt}]
    for prev in history_messages[-6:]:
        messages.append({"role": prev.role, "content": prev.content})
    messages.append({"role": "user", "content": user_prompt})

    payload = {
        "model": settings.ollama_model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0.2},
    }

    try:
        with httpx.Client(timeout=float(settings.ollama_timeout_seconds)) as client:
            response = client.post(f"{base_url}/api/chat", json=payload)
            if response.status_code == 404:
                raise ServiceUnavailableError(
                    f"Configured local model '{settings.ollama_model}' was not found in Ollama. "
                    f"Pull the model with: ollama pull {settings.ollama_model}"
                )
            response.raise_for_status()
            data = response.json()
    except ServiceUnavailableError:
        raise
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        logger.warning("Ollama unreachable at %s: %s", base_url, type(exc).__name__)
        raise ServiceUnavailableError(
            f"Local AI service (Ollama) is offline or timed out at {base_url}. "
            "All operational features continue working normally."
        ) from exc
    except (httpx.HTTPStatusError, httpx.RequestError, ValueError) as exc:
        logger.warning("Ollama chat error: %s", type(exc).__name__)
        raise ServiceUnavailableError(
            "Local AI service (Ollama) returned an unexpected response. Please verify Ollama is running cleanly."
        ) from exc

    content = ""
    if isinstance(data, dict):
        msg_obj = data.get("message")
        if isinstance(msg_obj, dict):
            content = str(msg_obj.get("content") or "").strip()
        elif isinstance(data.get("response"), str):
            content = str(data.get("response")).strip()

    if not content:
        raise ServiceUnavailableError("Local AI model returned an empty response.")

    model_used = str(data.get("model") or settings.ollama_model) if isinstance(data, dict) else settings.ollama_model
    return content, model_used


def list_conversations(db: Session, actor: User) -> list[AiConversationSummaryOut]:
    convs = list(
        db.scalars(
            select(AiConversation)
            .where(
                AiConversation.organization_id == actor.organization_id,
                AiConversation.user_id == actor.id,
                AiConversation.is_archived.is_(False),
            )
            .order_by(AiConversation.updated_at.desc())
            .limit(30)
        ).all()
    )
    summaries: list[AiConversationSummaryOut] = []
    for conv in convs:
        msg_count = int(
            db.scalar(select(func.count(AiMessage.id)).where(AiMessage.conversation_id == conv.id)) or 0
        )
        last_msg = db.scalar(
            select(AiMessage)
            .where(AiMessage.conversation_id == conv.id)
            .order_by(AiMessage.created_at.desc())
            .limit(1)
        )
        preview = (last_msg.content[:90] + "...") if (last_msg and len(last_msg.content) > 90) else (last_msg.content if last_msg else None)
        summaries.append(
            AiConversationSummaryOut(
                id=conv.id,
                title=conv.title,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
                message_count=msg_count,
                last_message_preview=preview,
            )
        )
    return summaries


def create_conversation(
    db: Session, actor: User, *, title: str | None = None
) -> AiConversationSummaryOut:
    conv = AiConversation(
        organization_id=actor.organization_id,
        user_id=actor.id,
        title=(title or "New Operations Conversation").strip()[:180],
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return AiConversationSummaryOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=0,
        last_message_preview=None,
    )


def get_conversation_detail(
    db: Session, actor: User, conversation_id: uuid.UUID
) -> AiConversationDetailOut:
    conv = db.get(AiConversation, conversation_id)
    if conv is None or conv.is_archived:
        raise NotFoundError("Conversation not found.")
    if conv.organization_id != actor.organization_id or conv.user_id != actor.id:
        raise ForbiddenError("You can only access your own AI Assistant conversations.")
    msgs = list(
        db.scalars(
            select(AiMessage)
            .where(AiMessage.conversation_id == conv.id)
            .order_by(AiMessage.created_at.asc())
        ).all()
    )
    return AiConversationDetailOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[AiMessageOut.model_validate(m) for m in msgs],
    )


def delete_conversation(db: Session, actor: User, conversation_id: uuid.UUID) -> None:
    conv = db.get(AiConversation, conversation_id)
    if conv is None or conv.is_archived:
        raise NotFoundError("Conversation not found.")
    if conv.organization_id != actor.organization_id or conv.user_id != actor.id:
        raise ForbiddenError("You can only delete your own AI Assistant conversations.")
    conv.is_archived = True
    db.commit()


def send_chat_message(
    db: Session,
    actor: User,
    settings: Settings,
    payload: AiChatRequest,
) -> AiChatResponse:
    """Validate RBAC, fetch authorized read-only data, query Ollama, and persist chat history."""
    _validate_read_only_prompt(payload.message)
    _check_explicit_branch_mentions(db, actor, payload.message)

    if payload.conversation_id is not None:
        conv = db.get(AiConversation, payload.conversation_id)
        if conv is None or conv.is_archived:
            raise NotFoundError("Conversation not found.")
        if conv.organization_id != actor.organization_id or conv.user_id != actor.id:
            raise ForbiddenError("You can only continue your own AI Assistant conversations.")
        prior_messages = list(
            db.scalars(
                select(AiMessage)
                .where(AiMessage.conversation_id == conv.id)
                .order_by(AiMessage.created_at.asc())
            ).all()
        )
    else:
        title_snippet = payload.message.strip().splitlines()[0][:60]
        conv = AiConversation(
            organization_id=actor.organization_id,
            user_id=actor.id,
            title=title_snippet or "Operations Inquiry",
        )
        db.add(conv)
        db.flush()
        prior_messages = []

    intent = _classify_intent(payload.message, payload.intent_hint)
    data_snapshot, scope_label = _gather_authorized_data(
        db,
        actor,
        intent,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        employee_id=payload.employee_id,
    )

    system_prompt = (
        f"You are the Atri EMS AI Assistant supporting {actor.organization.name}.\n"
        "STRICT SECURITY & ACCURACY RULES:\n"
        "1. You are strictly READ-ONLY. Never claim to approve, reject, modify, delete, or alter any database record.\n"
        "2. Answer ONLY from the verified PostgreSQL Operational Data Snapshot below and prior conversation context.\n"
        "3. Never fabricate counts, branches, employees, or metrics not present in the snapshot.\n"
        "4. Respect the user's scope: "
        f"{scope_label}.\n"
        "5. Provide concise, actionable operational insights using bullet points where helpful.\n\n"
        f"VERIFIED OPERATIONAL DATA SNAPSHOT (JSON):\n{json.dumps(data_snapshot, ensure_ascii=True, default=str)}"
    )

    # Query local Ollama before committing chat turn so offline failures don't leave dangling half-turns
    assistant_text, model_used = _call_ollama_chat(
        settings,
        system_prompt=system_prompt,
        history_messages=prior_messages,
        user_prompt=payload.message.strip(),
    )

    user_msg = AiMessage(
        conversation_id=conv.id,
        role=AiMessageRole.USER.value,
        content=payload.message.strip(),
        intent_key=intent.value,
    )
    assistant_msg = AiMessage(
        conversation_id=conv.id,
        role=AiMessageRole.ASSISTANT.value,
        content=assistant_text,
        intent_key=intent.value,
        model_name=model_used,
        context_summary={
            "intent": intent.value,
            "scope": scope_label,
            "as_of_date": data_snapshot.get("as_of_date"),
        },
    )
    conv.updated_at = datetime.now(timezone.utc)
    db.add(user_msg)
    db.add(assistant_msg)

    audit_service.record_audit(
        db,
        event_type="ai_assistant.queried",
        entity_type="ai_conversation",
        entity_id=conv.id,
        actor=actor,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        description=f"Queried read-only AI Assistant ({intent.value}) using {model_used}.",
        changes={"intent": intent.value, "scope": scope_label, "model": model_used},
    )
    db.commit()
    db.refresh(conv)
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    msg_count = len(prior_messages) + 2
    return AiChatResponse(
        conversation=AiConversationSummaryOut(
            id=conv.id,
            title=conv.title,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            message_count=msg_count,
            last_message_preview=assistant_msg.content[:90],
        ),
        user_message=AiMessageOut.model_validate(user_msg),
        assistant_message=AiMessageOut.model_validate(assistant_msg),
        intent_used=intent,
        scope_label=scope_label,
        data_snapshot=data_snapshot,
    )
