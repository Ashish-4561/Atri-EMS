from __future__ import annotations

from datetime import date, datetime, time, timezone
import uuid

from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

from app.models.role import RoleCode
from app.models.task import SubmissionReviewStatus, Task, TaskPriority, TaskStatus, TaskSubmission
from app.models.user import User
from app.schemas.verification_audit import (
    VerificationHistoryItemOut,
    VerificationQueueItemOut,
)
from app.services.errors import ForbiddenError
from app.services.organization_service import get_accessible_branch_ids
from app.services.pagination import paginate_select
from app.services.task_service import _apply_task_scope_filter

_PRIORITY_ORDER = case(
    (Task.priority == TaskPriority.CRITICAL.value, 4),
    (Task.priority == TaskPriority.HIGH.value, 3),
    (Task.priority == TaskPriority.MEDIUM.value, 2),
    else_=1,
)


def list_verification_queue(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
    priority: TaskPriority | None = None,
    submitted_from: date | None = None,
    submitted_to: date | None = None,
    sort_by: str = "submitted_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[VerificationQueueItemOut], int, int]:
    if actor.role.code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees cannot access the manager verification queue.")

    stmt = select(Task).where(
        Task.status == TaskStatus.SUBMITTED_FOR_VERIFICATION.value,
        Task.is_archived.is_(False),
    )
    stmt, empty = _apply_task_scope_filter(stmt, actor)
    if empty:
        return [], 0, 1

    if branch_id is not None:
        stmt = stmt.where(Task.branch_id == branch_id)
    if department_id is not None:
        stmt = stmt.where(Task.department_id == department_id)
    if employee_id is not None:
        stmt = stmt.where(Task.assigned_employee_id == employee_id)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority.value)
    if submitted_from is not None:
        stmt = stmt.where(
            Task.submitted_at >= datetime.combine(submitted_from, time.min, tzinfo=timezone.utc)
        )
    if submitted_to is not None:
        stmt = stmt.where(
            Task.submitted_at <= datetime.combine(submitted_to, time.max, tzinfo=timezone.utc)
        )
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Task.task_code.ilike(pattern), Task.title.ilike(pattern)))

    sort_map = {
        "submitted_at": Task.submitted_at,
        "due_date": Task.due_date,
        "title": Task.title,
        "priority": _PRIORITY_ORDER,
    }
    sort_col = sort_map.get(sort_by, Task.submitted_at)
    stmt = stmt.order_by(sort_col.asc() if sort_order == "asc" else sort_col.desc())

    tasks, total, total_pages = paginate_select(db, stmt, page, page_size)

    items: list[VerificationQueueItemOut] = []
    for task in tasks:
        latest_sub = task.submissions[0] if task.submissions else None
        attachment_count = (
            len(latest_sub.attachments)
            if latest_sub and latest_sub.attachments
            else len(task.attachments)
        )
        items.append(
            VerificationQueueItemOut(
                task_id=task.id,
                task_code=task.task_code,
                title=task.title,
                priority=TaskPriority(task.priority),
                status=TaskStatus(task.status),
                due_date=str(task.due_date),
                submitted_at=task.submitted_at,
                submission_number=latest_sub.submission_number if latest_sub else 1,
                attachment_count=attachment_count,
                branch=task.branch,
                department=task.department,
                assigned_employee=task.assigned_employee,
            )
        )
    return items, total, total_pages


def list_verification_history(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
    review_status: SubmissionReviewStatus | None = None,
    submitted_from: date | None = None,
    submitted_to: date | None = None,
    sort_by: str = "submitted_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[VerificationHistoryItemOut], int, int]:
    stmt = (
        select(TaskSubmission)
        .join(Task, TaskSubmission.task_id == Task.id)
        .where(Task.organization_id == actor.organization_id)
    )
    role_code = actor.role.code

    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        if not allowed:
            return [], 0, 1
        stmt = stmt.where(Task.branch_id.in_(allowed))
    elif role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            return [], 0, 1
        stmt = stmt.where(
            Task.branch_id == actor.employee.branch_id,
            Task.department_id == actor.employee.department_id,
        )
    elif role_code == RoleCode.EMPLOYEE.value:
        if actor.employee is None:
            stmt = stmt.where(TaskSubmission.submitted_by_user_id == actor.id)
        else:
            stmt = stmt.where(
                or_(
                    TaskSubmission.submitted_by_employee_id == actor.employee.id,
                    TaskSubmission.submitted_by_user_id == actor.id,
                    Task.assigned_employee_id == actor.employee.id,
                )
            )

    if branch_id is not None:
        stmt = stmt.where(Task.branch_id == branch_id)
    if department_id is not None:
        stmt = stmt.where(Task.department_id == department_id)
    if employee_id is not None:
        stmt = stmt.where(
            or_(
                TaskSubmission.submitted_by_employee_id == employee_id,
                Task.assigned_employee_id == employee_id,
            )
        )
    if review_status is not None:
        stmt = stmt.where(TaskSubmission.review_status == review_status.value)
    if submitted_from is not None:
        stmt = stmt.where(
            TaskSubmission.submitted_at
            >= datetime.combine(submitted_from, time.min, tzinfo=timezone.utc)
        )
    if submitted_to is not None:
        stmt = stmt.where(
            TaskSubmission.submitted_at
            <= datetime.combine(submitted_to, time.max, tzinfo=timezone.utc)
        )
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Task.task_code.ilike(pattern),
                Task.title.ilike(pattern),
                TaskSubmission.review_remarks.ilike(pattern),
                TaskSubmission.submission_notes.ilike(pattern),
            )
        )

    sort_map = {
        "submitted_at": TaskSubmission.submitted_at,
        "reviewed_at": TaskSubmission.reviewed_at,
        "submission_number": TaskSubmission.submission_number,
    }
    sort_col = sort_map.get(sort_by, TaskSubmission.submitted_at)
    stmt = stmt.order_by(sort_col.asc() if sort_order == "asc" else sort_col.desc())

    submissions, total, total_pages = paginate_select(db, stmt, page, page_size)

    items: list[VerificationHistoryItemOut] = []
    for sub in submissions:
        task = sub.task
        items.append(
            VerificationHistoryItemOut(
                submission_id=sub.id,
                task_id=task.id,
                task_code=task.task_code,
                task_title=task.title,
                task_status=TaskStatus(task.status),
                task_is_archived=task.is_archived,
                submission_number=sub.submission_number,
                submitted_at=sub.submitted_at,
                submission_notes=sub.submission_notes,
                review_status=SubmissionReviewStatus(sub.review_status),
                reviewed_at=sub.reviewed_at,
                review_remarks=sub.review_remarks,
                branch=task.branch,
                department=task.department,
                assigned_employee=sub.submitted_by_employee or task.assigned_employee,
                submitted_by_user=sub.submitted_by_user,
                reviewed_by_user=sub.reviewed_by_user,
                attachments=sub.attachments,
            )
        )
    return items, total, total_pages
