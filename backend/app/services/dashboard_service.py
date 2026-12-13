from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.role import RoleCode
from app.models.task import Task, TaskActivityLog, TaskStatus
from app.models.user import User
from app.schemas.dashboard import (
    DashboardActivityOut,
    ExecutionDashboardSummary,
    TaskExecutionCounts,
)
from app.schemas.tasks import TaskOut
from app.schemas.verification_audit import AuditLogOut
from app.services import audit_service, verification_service
from app.services.task_service import _apply_task_scope_filter


def get_execution_dashboard_summary(db: Session, actor: User) -> ExecutionDashboardSummary:
    """Compute role-scoped task execution, verification, and audit summaries."""
    is_employee = actor.role.code == RoleCode.EMPLOYEE.value

    base_stmt = select(Task).where(Task.is_archived.is_(False))
    scoped_stmt, empty = _apply_task_scope_filter(base_stmt, actor)

    recent_verifications, _, _ = verification_service.list_verification_history(
        db, actor, page=1, page_size=5
    )

    recent_audit_logs: list[AuditLogOut] = []
    if not is_employee:
        audit_items, _, _ = audit_service.list_audit_logs(db, actor, page=1, page_size=6)
        recent_audit_logs = [AuditLogOut.model_validate(item) for item in audit_items]

    if empty:
        return ExecutionDashboardSummary(
            role_code=actor.role.code,
            is_employee_view=is_employee,
            counts=TaskExecutionCounts(),
            attention_tasks=[],
            recently_updated_tasks=[],
            recent_activities=[],
            recent_verifications=recent_verifications,
            recent_audit_logs=recent_audit_logs,
        )

    scoped_tasks = list(db.scalars(scoped_stmt).unique().all())

    counts = TaskExecutionCounts(
        total_active=len(scoped_tasks),
        pending=sum(1 for t in scoped_tasks if t.status == TaskStatus.PENDING.value),
        in_progress=sum(1 for t in scoped_tasks if t.status == TaskStatus.IN_PROGRESS.value),
        submitted_for_verification=sum(
            1 for t in scoped_tasks if t.status == TaskStatus.SUBMITTED_FOR_VERIFICATION.value
        ),
        approved=sum(1 for t in scoped_tasks if t.status == TaskStatus.APPROVED.value),
        rejected=sum(1 for t in scoped_tasks if t.status == TaskStatus.REJECTED.value),
        overdue=sum(1 for t in scoped_tasks if t.status == TaskStatus.OVERDUE.value),
        delegated=sum(1 for t in scoped_tasks if t.is_delegated),
    )

    if is_employee:
        attention_priority = {
            TaskStatus.REJECTED.value: 0,
            TaskStatus.OVERDUE.value: 1,
            TaskStatus.PENDING.value: 2,
            TaskStatus.IN_PROGRESS.value: 3,
        }
    else:
        attention_priority = {
            TaskStatus.SUBMITTED_FOR_VERIFICATION.value: 0,
            TaskStatus.REJECTED.value: 1,
            TaskStatus.OVERDUE.value: 2,
        }

    attention = [t for t in scoped_tasks if t.status in attention_priority]
    attention.sort(key=lambda t: (attention_priority[t.status], t.due_date))

    recently_updated = sorted(
        scoped_tasks,
        key=lambda t: t.updated_at,
        reverse=True,
    )[:6]

    scoped_task_ids = [t.id for t in scoped_tasks]
    recent_activities: list[DashboardActivityOut] = []
    if scoped_task_ids:
        task_map = {t.id: t for t in scoped_tasks}
        logs = list(
            db.scalars(
                select(TaskActivityLog)
                .where(TaskActivityLog.task_id.in_(scoped_task_ids))
                .order_by(TaskActivityLog.created_at.desc())
                .limit(10)
            )
            .unique()
            .all()
        )
        for log in logs:
            parent_task = task_map.get(log.task_id)
            if parent_task is None:
                continue
            recent_activities.append(
                DashboardActivityOut(
                    id=log.id,
                    task_id=log.task_id,
                    task_code=parent_task.task_code,
                    task_title=parent_task.title,
                    activity_type=log.activity_type,
                    description=log.description,
                    actor_name=log.actor_user.full_name if log.actor_user else None,
                    created_at=log.created_at,
                )
            )

    return ExecutionDashboardSummary(
        role_code=actor.role.code,
        is_employee_view=is_employee,
        counts=counts,
        attention_tasks=[TaskOut.model_validate(t) for t in attention[:8]],
        recently_updated_tasks=[TaskOut.model_validate(t) for t in recently_updated],
        recent_activities=recent_activities,
        recent_verifications=recent_verifications,
        recent_audit_logs=recent_audit_logs,
    )
