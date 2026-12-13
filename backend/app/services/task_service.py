from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta, timezone
import uuid

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.models.attachment import TaskSubmissionAttachment
from app.models.automation import NotificationCategory, NotificationType
from app.models.branch import Branch
from app.models.department import Department
from app.models.employee import Employee
from app.models.role import RoleCode
from app.models.task import (
    AssignmentType,
    RecurrenceFrequency,
    SubmissionReviewStatus,
    Task,
    TaskActivityLog,
    TaskActivityType,
    TaskAssignment,
    TaskPriority,
    TaskRecurrenceRule,
    TaskStatus,
    TaskSubmission,
)
from app.models.task_session import TaskSession
from app.models.user import User
from app.schemas.tasks import (
    RecurrenceRuleCreate,
    RecurrenceRuleUpdate,
    TaskCreate,
    TaskSessionCreate,
    TaskSessionUpdate,
    TaskStatusUpdate,
    TaskUpdate,
)
from app.services import audit_service, notification_service
from app.services.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.services.organization_service import get_accessible_branch_ids
from app.services.pagination import paginate_select

_EMPLOYEE_ALLOWED_TARGET_STATUSES = {
    TaskStatus.IN_PROGRESS.value,
    TaskStatus.SUBMITTED_FOR_VERIFICATION.value,
}


def _generate_task_code() -> str:
    return f"TSK-{uuid.uuid4().hex[:8].upper()}"


def _assert_write_scope(
    actor: User,
    branch_id: uuid.UUID,
    department_id: uuid.UUID | None,
) -> None:
    role_code = actor.role.code
    if role_code == RoleCode.SUPER_ADMIN.value:
        return
    if role_code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees are not authorized to create or modify tasks.")
    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        if branch_id not in allowed:
            raise ForbiddenError("You do not have permission to manage tasks for this branch.")
        return
    if role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            raise ForbiddenError("Department Manager must be linked to an employee profile.")
        if actor.employee.branch_id != branch_id:
            raise ForbiddenError("You can only manage tasks in your assigned branch.")
        if department_id != actor.employee.department_id:
            raise ForbiddenError("You can only manage tasks in your assigned department.")


def _assert_read_scope(actor: User, task: Task) -> None:
    if task.organization_id != actor.organization_id:
        raise NotFoundError("Task not found.")
    role_code = actor.role.code
    if role_code == RoleCode.SUPER_ADMIN.value:
        return
    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        if task.branch_id not in allowed:
            raise ForbiddenError("You do not have access to tasks outside your assigned branches.")
        return
    if role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            raise ForbiddenError("Department Manager profile is not linked.")
        in_dept = (
            task.branch_id == actor.employee.branch_id
            and task.department_id == actor.employee.department_id
        )
        is_assigned = task.assigned_employee_id == actor.employee.id
        if not (in_dept or is_assigned):
            raise ForbiddenError("You can only view tasks in your department.")
        return
    if role_code == RoleCode.EMPLOYEE.value:
        if actor.employee is None or task.assigned_employee_id != actor.employee.id:
            raise ForbiddenError("You can only view tasks assigned to you.")


def _validate_task_relations(
    db: Session,
    *,
    organization_id: uuid.UUID,
    branch_id: uuid.UUID,
    department_id: uuid.UUID | None,
    assigned_employee_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
    require_active_branch: bool = False,
) -> None:
    branch = db.get(Branch, branch_id)
    if branch is None or branch.organization_id != organization_id:
        raise NotFoundError("Selected branch not found.")
    if require_active_branch and not branch.is_active:
        raise BadRequestError("Cannot assign tasks to an inactive branch.")

    if department_id is not None:
        dept = db.get(Department, department_id)
        if dept is None or dept.organization_id != organization_id:
            raise NotFoundError("Selected department not found.")

    if session_id is not None:
        sess = db.get(TaskSession, session_id)
        if sess is None or sess.organization_id != organization_id:
            raise NotFoundError("Selected session not found.")

    if assigned_employee_id is not None:
        emp = db.get(Employee, assigned_employee_id)
        if emp is None or emp.organization_id != organization_id:
            raise NotFoundError("Selected employee not found.")
        if emp.branch_id != branch_id:
            raise BadRequestError("Assigned employee must belong to the selected branch.")
        if department_id is not None and emp.department_id != department_id:
            raise BadRequestError("Assigned employee must belong to the selected department.")


# --- Task Sessions ---


def list_sessions(
    db: Session,
    actor: User,
    *,
    is_active: bool | None = None,
) -> list[TaskSession]:
    stmt = (
        select(TaskSession)
        .where(TaskSession.organization_id == actor.organization_id)
        .order_by(TaskSession.display_order.asc(), TaskSession.name.asc())
    )
    if is_active is not None:
        stmt = stmt.where(TaskSession.is_active == is_active)
    return list(db.scalars(stmt).all())


def create_session(
    db: Session,
    payload: TaskSessionCreate,
    actor: User,
) -> TaskSession:
    if (
        db.scalar(
            select(TaskSession).where(
                TaskSession.organization_id == actor.organization_id,
                TaskSession.code == payload.code,
            )
        )
        is not None
    ):
        raise ConflictError(f"Session code '{payload.code}' already exists.")
    session_obj = TaskSession(organization_id=actor.organization_id, **payload.model_dump())
    db.add(session_obj)
    db.flush()
    audit_service.record_audit(
        db,
        event_type="session.created",
        entity_type="task_session",
        entity_id=session_obj.id,
        actor=actor,
        description=f"Created task session {session_obj.name} ({session_obj.code})",
        changes={"after": payload.model_dump(mode="json")},
    )
    db.commit()
    db.refresh(session_obj)
    return session_obj


def update_session(
    db: Session,
    session_id: uuid.UUID,
    payload: TaskSessionUpdate,
    actor: User,
) -> TaskSession:
    session_obj = db.get(TaskSession, session_id)
    if session_obj is None or session_obj.organization_id != actor.organization_id:
        raise NotFoundError("Session not found.")

    updates = payload.model_dump(exclude_unset=True)
    before_snapshot = {
        field: getattr(session_obj, field)
        for field in ("code", "name", "start_time", "end_time", "display_order", "is_active")
    }
    clear_times = updates.pop("clear_times", False)

    if "code" in updates and updates["code"] != session_obj.code:
        if (
            db.scalar(
                select(TaskSession).where(
                    TaskSession.organization_id == actor.organization_id,
                    TaskSession.code == updates["code"],
                )
            )
            is not None
        ):
            raise ConflictError(f"Session code '{updates['code']}' already exists.")

    for field, value in updates.items():
        setattr(session_obj, field, value)

    if clear_times:
        session_obj.start_time = None
        session_obj.end_time = None
    elif (session_obj.start_time is None) != (session_obj.end_time is None):
        raise BadRequestError("Provide both start_time and end_time, or clear both for Anytime.")
    elif (
        session_obj.start_time is not None
        and session_obj.end_time is not None
        and session_obj.end_time <= session_obj.start_time
    ):
        raise BadRequestError("end_time must be after start_time.")

    audit_service.record_audit(
        db,
        event_type="session.updated",
        entity_type="task_session",
        entity_id=session_obj.id,
        actor=actor,
        description=f"Updated task session {session_obj.name} ({session_obj.code})",
        changes={
            "before": before_snapshot,
            "after": {
                field: getattr(session_obj, field)
                for field in ("code", "name", "start_time", "end_time", "display_order", "is_active")
            },
        },
    )

    db.commit()
    db.refresh(session_obj)
    return session_obj


# --- Tasks ---


def _apply_task_scope_filter(stmt, actor: User):
    stmt = stmt.where(Task.organization_id == actor.organization_id)
    role_code = actor.role.code
    if role_code == RoleCode.SUPER_ADMIN.value:
        return stmt, False
    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        if not allowed:
            return stmt, True
        return stmt.where(Task.branch_id.in_(allowed)), False
    if role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            return stmt, True
        return (
            stmt.where(
                or_(
                    (Task.branch_id == actor.employee.branch_id)
                    & (Task.department_id == actor.employee.department_id),
                    Task.assigned_employee_id == actor.employee.id,
                )
            ),
            False,
        )
    if actor.employee is None:
        return stmt, True
    return stmt.where(Task.assigned_employee_id == actor.employee.id), False


def list_tasks(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    assigned_employee_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    priority: TaskPriority | None = None,
    status: TaskStatus | None = None,
    due_date: date | None = None,
    due_from: date | None = None,
    due_to: date | None = None,
    is_archived: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Task], int, int]:
    stmt = select(Task).where(Task.is_archived == is_archived).order_by(Task.due_date.asc(), Task.created_at.desc())
    stmt, empty = _apply_task_scope_filter(stmt, actor)
    if empty:
        return [], 0, 1

    if branch_id is not None:
        stmt = stmt.where(Task.branch_id == branch_id)
    if department_id is not None:
        stmt = stmt.where(Task.department_id == department_id)
    if assigned_employee_id is not None:
        stmt = stmt.where(Task.assigned_employee_id == assigned_employee_id)
    if session_id is not None:
        stmt = stmt.where(Task.session_id == session_id)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority.value)
    if status is not None:
        stmt = stmt.where(Task.status == status.value)
    if due_date is not None:
        stmt = stmt.where(Task.due_date == due_date)
    if due_from is not None:
        stmt = stmt.where(Task.due_date >= due_from)
    if due_to is not None:
        stmt = stmt.where(Task.due_date <= due_to)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Task.task_code.ilike(pattern),
                Task.title.ilike(pattern),
                Task.description.ilike(pattern),
            )
        )

    return paginate_select(db, stmt, page, page_size)


def get_task(db: Session, actor: User, task_id: uuid.UUID) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise NotFoundError("Task not found.")
    _assert_read_scope(actor, task)
    return task


def log_task_activity(
    db: Session,
    task_id: uuid.UUID,
    activity_type: TaskActivityType,
    description: str,
    actor_user_id: uuid.UUID | None,
) -> None:
    """Append an immutable activity log entry for a task."""
    db.add(
        TaskActivityLog(
            task_id=task_id,
            activity_type=activity_type.value,
            description=description,
            actor_user_id=actor_user_id,
        )
    )


def record_assignment(
    db: Session,
    task: Task,
    employee_id: uuid.UUID,
    assigned_by_user_id: uuid.UUID,
    notes: str | None = None,
    *,
    previous_employee_id: uuid.UUID | None = None,
    assignment_type: AssignmentType = AssignmentType.ASSIGNED,
    reason: str | None = None,
) -> None:
    db.execute(
        update(TaskAssignment)
        .where(TaskAssignment.task_id == task.id, TaskAssignment.is_current.is_(True))
        .values(is_current=False)
    )
    db.add(
        TaskAssignment(
            task_id=task.id,
            employee_id=employee_id,
            previous_employee_id=previous_employee_id,
            assigned_by_user_id=assigned_by_user_id,
            assignment_type=assignment_type.value,
            is_current=True,
            reason=reason,
            notes=notes,
        )
    )


def create_task(db: Session, actor: User, payload: TaskCreate) -> Task:
    _validate_task_relations(
        db,
        organization_id=actor.organization_id,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        assigned_employee_id=payload.assigned_employee_id,
        session_id=payload.session_id,
        require_active_branch=True,
    )
    _assert_write_scope(actor, payload.branch_id, payload.department_id)

    task = Task(
        organization_id=actor.organization_id,
        task_code=_generate_task_code(),
        title=payload.title,
        description=payload.description,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        assigned_employee_id=payload.assigned_employee_id,
        session_id=payload.session_id,
        priority=payload.priority.value,
        status=TaskStatus.PENDING.value,
        start_date=payload.start_date,
        due_date=payload.due_date,
        due_time=payload.due_time,
        created_by_user_id=actor.id,
    )
    db.add(task)
    db.flush()

    log_task_activity(
        db,
        task.id,
        TaskActivityType.TASK_CREATED,
        f"Task '{task.title}' created ({task.priority} priority, due {task.due_date}).",
        actor.id,
    )

    if payload.assigned_employee_id is not None:
        record_assignment(
            db,
            task,
            payload.assigned_employee_id,
            actor.id,
            "Initial assignment",
            assignment_type=AssignmentType.ASSIGNED,
        )
        emp = db.get(Employee, payload.assigned_employee_id)
        emp_label = f"{emp.full_name} ({emp.employee_code})" if emp else str(payload.assigned_employee_id)
        log_task_activity(
            db,
            task.id,
            TaskActivityType.TASK_ASSIGNED,
            f"Assigned to {emp_label}.",
            actor.id,
        )
        rec_uid = notification_service.resolve_user_id_for_employee(db, payload.assigned_employee_id)
        if rec_uid is not None and rec_uid != actor.id:
            notification_service.notify_user(
                db,
                recipient_user_id=rec_uid,
                notification_type=NotificationType.TASK_ASSIGNED,
                category=NotificationCategory.TASKS,
                title=f"New Task Assigned: {task.title}",
                message=f"You have been assigned task {task.task_code} (Due {task.due_date}).",
                entity_type="task",
                entity_id=task.id,
                email_template_key="task_assigned",
                email_dedupe_key=f"email:task_assigned:{task.id}:{rec_uid}",
            )

    audit_service.record_audit(
        db,
        event_type="task.created",
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Created task {task.task_code} ({task.title})",
        changes={
            "after": {
                "task_code": task.task_code,
                "title": task.title,
                "priority": task.priority,
                "due_date": str(task.due_date),
                "assigned_employee_id": (
                    str(task.assigned_employee_id) if task.assigned_employee_id else None
                ),
            }
        },
    )

    db.commit()
    db.refresh(task)
    return task


def update_task(db: Session, actor: User, task_id: uuid.UUID, payload: TaskUpdate) -> Task:
    task = get_task(db, actor, task_id)
    _assert_write_scope(actor, task.branch_id, task.department_id)

    updates = payload.model_dump(exclude_unset=True)
    clear_department = updates.pop("clear_department", False)
    clear_assigned_employee = updates.pop("clear_assigned_employee", False)
    clear_session = updates.pop("clear_session", False)
    assignment_notes = updates.pop("assignment_notes", None)

    target_branch_id = updates.get("branch_id", task.branch_id)
    target_department_id = None if clear_department else updates.get("department_id", task.department_id)
    target_employee_id = (
        None if clear_assigned_employee else updates.get("assigned_employee_id", task.assigned_employee_id)
    )
    target_session_id = None if clear_session else updates.get("session_id", task.session_id)

    _validate_task_relations(
        db,
        organization_id=actor.organization_id,
        branch_id=target_branch_id,
        department_id=target_department_id,
        assigned_employee_id=target_employee_id,
        session_id=target_session_id,
    )
    _assert_write_scope(actor, target_branch_id, target_department_id)

    target_start = updates.get("start_date", task.start_date)
    target_due = updates.get("due_date", task.due_date)
    if target_due < target_start:
        raise BadRequestError("due_date cannot be earlier than start_date.")

    previous_employee_id = task.assigned_employee_id
    before_task = {
        "title": task.title,
        "priority": task.priority,
        "branch_id": str(task.branch_id),
        "department_id": str(task.department_id) if task.department_id else None,
        "assigned_employee_id": str(task.assigned_employee_id) if task.assigned_employee_id else None,
        "start_date": str(task.start_date),
        "due_date": str(task.due_date),
    }

    for field in ("title", "description", "start_date", "due_date", "due_time"):
        if field in updates:
            setattr(task, field, updates[field])
    if "priority" in updates and updates["priority"] is not None:
        task.priority = updates["priority"].value

    task.branch_id = target_branch_id
    task.department_id = target_department_id
    task.assigned_employee_id = target_employee_id
    task.session_id = target_session_id

    if target_employee_id != previous_employee_id:
        if target_employee_id is not None:
            a_type = (
                AssignmentType.REASSIGNED
                if previous_employee_id is not None
                else AssignmentType.ASSIGNED
            )
            record_assignment(
                db,
                task,
                target_employee_id,
                actor.id,
                assignment_notes,
                previous_employee_id=previous_employee_id,
                assignment_type=a_type,
            )
            new_emp = db.get(Employee, target_employee_id)
            new_label = f"{new_emp.full_name} ({new_emp.employee_code})" if new_emp else str(target_employee_id)
            log_task_activity(
                db,
                task.id,
                TaskActivityType.TASK_REASSIGNED if previous_employee_id else TaskActivityType.TASK_ASSIGNED,
                f"Task {'reassigned' if previous_employee_id else 'assigned'} to {new_label}.",
                actor.id,
            )
            rec_uid = notification_service.resolve_user_id_for_employee(db, target_employee_id)
            if rec_uid is not None and rec_uid != actor.id:
                ntype = (
                    NotificationType.TASK_REASSIGNED
                    if previous_employee_id
                    else NotificationType.TASK_ASSIGNED
                )
                notification_service.notify_user(
                    db,
                    recipient_user_id=rec_uid,
                    notification_type=ntype,
                    category=NotificationCategory.TASKS,
                    title=f"Task {'Reassigned' if previous_employee_id else 'Assigned'}: {task.title}",
                    message=f"Task {task.task_code} (Due {task.due_date}) is now assigned to you.",
                    entity_type="task",
                    entity_id=task.id,
                    email_template_key="task_assigned",
                )
        else:
            db.execute(
                update(TaskAssignment)
                .where(TaskAssignment.task_id == task.id, TaskAssignment.is_current.is_(True))
                .values(is_current=False)
            )

    audit_service.record_audit(
        db,
        event_type="task.updated",
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Updated task {task.task_code} ({task.title})",
        changes={
            "before": before_task,
            "after": {
                "title": task.title,
                "priority": task.priority,
                "branch_id": str(task.branch_id),
                "department_id": str(task.department_id) if task.department_id else None,
                "assigned_employee_id": (
                    str(task.assigned_employee_id) if task.assigned_employee_id else None
                ),
                "start_date": str(task.start_date),
                "due_date": str(task.due_date),
            },
        },
    )

    db.commit()
    db.refresh(task)
    return task


def update_task_status(
    db: Session,
    actor: User,
    task_id: uuid.UUID,
    payload: TaskStatusUpdate,
) -> Task:
    task = get_task(db, actor, task_id)
    target_status = payload.status.value
    role_code = actor.role.code

    if role_code == RoleCode.EMPLOYEE.value:
        if target_status not in _EMPLOYEE_ALLOWED_TARGET_STATUSES:
            raise ForbiddenError(
                "Employees can only move assigned tasks to In Progress or Submitted for Verification."
            )
        if task.status in (TaskStatus.APPROVED.value, TaskStatus.CANCELLED.value):
            raise BadRequestError(f"Cannot modify a task that is already {task.status}.")
    else:
        _assert_write_scope(actor, task.branch_id, task.department_id)

    now = datetime.now(timezone.utc)
    previous_status = task.status
    task.status = target_status
    if payload.completion_notes is not None:
        task.completion_notes = payload.completion_notes

    if target_status == TaskStatus.IN_PROGRESS.value:
        if task.started_at is None:
            task.started_at = now
        log_task_activity(
            db,
            task.id,
            TaskActivityType.TASK_STARTED,
            f"Task moved to in_progress (from {previous_status}).",
            actor.id,
        )
    elif target_status == TaskStatus.SUBMITTED_FOR_VERIFICATION.value:
        prev_max = db.scalar(
            select(func.coalesce(func.max(TaskSubmission.submission_number), 0)).where(
                TaskSubmission.task_id == task.id
            )
        )
        next_num = int(prev_max or 0) + 1
        submission = TaskSubmission(
            task_id=task.id,
            submission_number=next_num,
            submitted_by_user_id=actor.id,
            submitted_by_employee_id=(
                actor.employee.id if actor.employee else task.assigned_employee_id
            ),
            submitted_at=now,
            submission_notes=payload.completion_notes,
            review_status=SubmissionReviewStatus.PENDING_REVIEW.value,
        )
        db.add(submission)
        db.flush()
        for attachment in (
            db.scalars(
                select(TaskSubmissionAttachment).where(
                    TaskSubmissionAttachment.task_id == task.id,
                    TaskSubmissionAttachment.submission_id.is_(None),
                )
            )
            .unique()
            .all()
        ):
            attachment.submission_id = submission.id
        task.submitted_at = now
        task.submitted_by_user_id = actor.id
        log_task_activity(
            db,
            task.id,
            TaskActivityType.TASK_RESUBMITTED if next_num > 1 else TaskActivityType.TASK_SUBMITTED,
            f"Submission #{next_num} sent for verification.",
            actor.id,
        )
    elif target_status == TaskStatus.APPROVED.value:
        if (
            task.submitted_by_user_id == actor.id
            or (actor.employee is not None and task.assigned_employee_id == actor.employee.id)
        ):
            raise ForbiddenError("Reviewers cannot approve their own work.")
        task.verified_at = now
        task.verified_by_user_id = actor.id
        task.progress_percent = 100
        log_task_activity(
            db,
            task.id,
            TaskActivityType.TASK_APPROVED,
            "Task marked as approved.",
            actor.id,
        )
    elif target_status == TaskStatus.REJECTED.value:
        if (
            task.submitted_by_user_id == actor.id
            or (actor.employee is not None and task.assigned_employee_id == actor.employee.id)
        ):
            raise ForbiddenError("Reviewers cannot reject their own work.")
        task.rejected_at = now
        task.rejected_by_user_id = actor.id
        task.rejection_reason = payload.completion_notes or task.rejection_reason
        log_task_activity(
            db,
            task.id,
            TaskActivityType.TASK_REJECTED,
            f"Task marked as rejected.{f' Reason: {payload.completion_notes}' if payload.completion_notes else ''}",
            actor.id,
        )
    elif target_status != previous_status:
        log_task_activity(
            db,
            task.id,
            TaskActivityType.STATUS_CHANGED,
            f"Status changed from {previous_status} to {target_status}.",
            actor.id,
        )

    audit_service.record_audit(
        db,
        event_type="task.status_changed",
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Changed task {task.task_code} status from {previous_status} to {target_status}",
        changes={"before": {"status": previous_status}, "after": {"status": target_status}},
    )

    db.commit()
    db.refresh(task)
    return task


def archive_task(db: Session, actor: User, task_id: uuid.UUID, is_archived: bool) -> Task:
    task = get_task(db, actor, task_id)
    _assert_write_scope(actor, task.branch_id, task.department_id)
    previous_archived = task.is_archived
    task.is_archived = is_archived
    log_task_activity(
        db,
        task.id,
        TaskActivityType.TASK_ARCHIVED if is_archived else TaskActivityType.TASK_RESTORED,
        "Task archived." if is_archived else "Task restored from archive.",
        actor.id,
    )
    audit_service.record_audit(
        db,
        event_type="task.archived" if is_archived else "task.restored",
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"{'Archived' if is_archived else 'Restored'} task {task.task_code} ({task.title})",
        changes={
            "before": {"is_archived": previous_archived},
            "after": {"is_archived": is_archived},
        },
    )
    db.commit()
    db.refresh(task)
    return task


# --- Recurrence Rules & Duplicate-Safe Task Generation ---


def list_recurrence_rules(
    db: Session,
    actor: User,
    *,
    branch_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[TaskRecurrenceRule], int, int]:
    stmt = (
        select(TaskRecurrenceRule)
        .where(TaskRecurrenceRule.organization_id == actor.organization_id)
        .order_by(TaskRecurrenceRule.created_at.desc())
    )
    role_code = actor.role.code
    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        if not allowed:
            return [], 0, 1
        stmt = stmt.where(TaskRecurrenceRule.branch_id.in_(allowed))
    elif role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            return [], 0, 1
        stmt = stmt.where(
            TaskRecurrenceRule.branch_id == actor.employee.branch_id,
            TaskRecurrenceRule.department_id == actor.employee.department_id,
        )
    elif role_code == RoleCode.EMPLOYEE.value:
        if actor.employee is None:
            return [], 0, 1
        stmt = stmt.where(TaskRecurrenceRule.assigned_employee_id == actor.employee.id)

    if branch_id is not None:
        stmt = stmt.where(TaskRecurrenceRule.branch_id == branch_id)
    if is_active is not None:
        stmt = stmt.where(TaskRecurrenceRule.is_active == is_active)

    return paginate_select(db, stmt, page, page_size)


def create_recurrence_rule(
    db: Session,
    actor: User,
    payload: RecurrenceRuleCreate,
) -> TaskRecurrenceRule:
    _validate_task_relations(
        db,
        organization_id=actor.organization_id,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        assigned_employee_id=payload.assigned_employee_id,
        session_id=payload.session_id,
        require_active_branch=True,
    )
    _assert_write_scope(actor, payload.branch_id, payload.department_id)

    days_str = (
        ",".join(str(d) for d in sorted(set(payload.days_of_week)))
        if payload.days_of_week
        else None
    )
    rule = TaskRecurrenceRule(
        organization_id=actor.organization_id,
        title=payload.title,
        description=payload.description,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        assigned_employee_id=payload.assigned_employee_id,
        session_id=payload.session_id,
        priority=payload.priority.value,
        frequency=payload.frequency.value,
        interval_value=payload.interval_value,
        days_of_week=days_str,
        day_of_month=payload.day_of_month,
        due_time=payload.due_time,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=payload.is_active,
        created_by_user_id=actor.id,
    )
    db.add(rule)
    db.flush()
    audit_service.record_audit(
        db,
        event_type="recurrence_rule.created",
        entity_type="recurrence_rule",
        entity_id=rule.id,
        actor=actor,
        branch_id=rule.branch_id,
        department_id=rule.department_id,
        description=f"Created recurrence rule {rule.title} ({rule.frequency})",
        changes={
            "after": {
                "title": rule.title,
                "frequency": rule.frequency,
                "interval_value": rule.interval_value,
                "start_date": str(rule.start_date),
            }
        },
    )
    db.commit()
    db.refresh(rule)
    return rule


def update_recurrence_rule(
    db: Session,
    actor: User,
    rule_id: uuid.UUID,
    payload: RecurrenceRuleUpdate,
) -> TaskRecurrenceRule:
    rule = db.get(TaskRecurrenceRule, rule_id)
    if rule is None or rule.organization_id != actor.organization_id:
        raise NotFoundError("Recurrence rule not found.")
    _assert_write_scope(actor, rule.branch_id, rule.department_id)

    updates = payload.model_dump(exclude_unset=True)
    target_branch = updates.get("branch_id", rule.branch_id)
    target_dept = updates.get("department_id", rule.department_id)
    target_emp = updates.get("assigned_employee_id", rule.assigned_employee_id)
    target_session = updates.get("session_id", rule.session_id)

    _validate_task_relations(
        db,
        organization_id=actor.organization_id,
        branch_id=target_branch,
        department_id=target_dept,
        assigned_employee_id=target_emp,
        session_id=target_session,
    )
    _assert_write_scope(actor, target_branch, target_dept)

    if "days_of_week" in updates:
        days = updates.pop("days_of_week")
        rule.days_of_week = (
            ",".join(str(d) for d in sorted(set(days))) if days else None
        )

    for field, value in updates.items():
        if field in ("priority", "frequency") and value is not None:
            setattr(rule, field, value.value)
        else:
            setattr(rule, field, value)

    if rule.end_date is not None and rule.end_date < rule.start_date:
        raise BadRequestError("end_date cannot be earlier than start_date.")

    audit_service.record_audit(
        db,
        event_type="recurrence_rule.updated",
        entity_type="recurrence_rule",
        entity_id=rule.id,
        actor=actor,
        branch_id=rule.branch_id,
        department_id=rule.department_id,
        description=f"Updated recurrence rule {rule.title}",
        changes={"after": {"title": rule.title, "frequency": rule.frequency, "is_active": rule.is_active}},
    )

    db.commit()
    db.refresh(rule)
    return rule


def _matches_rule_on_date(rule: TaskRecurrenceRule, target: date) -> bool:
    if target < rule.start_date:
        return False
    if rule.end_date is not None and target > rule.end_date:
        return False

    interval = max(1, rule.interval_value)

    if rule.frequency == RecurrenceFrequency.DAILY.value:
        return (target - rule.start_date).days % interval == 0

    if rule.frequency == RecurrenceFrequency.WEEKLY.value:
        start_monday = rule.start_date - timedelta(days=rule.start_date.weekday())
        target_monday = target - timedelta(days=target.weekday())
        weeks_diff = (target_monday - start_monday).days // 7
        if weeks_diff % interval != 0:
            return False
        if rule.days_of_week:
            allowed_days = {int(x) for x in rule.days_of_week.split(",") if x}
            return target.isoweekday() in allowed_days
        return target.isoweekday() == rule.start_date.isoweekday()

    if rule.frequency == RecurrenceFrequency.MONTHLY.value:
        months_diff = (target.year - rule.start_date.year) * 12 + (
            target.month - rule.start_date.month
        )
        if months_diff % interval != 0:
            return False
        desired_day = rule.day_of_month or rule.start_date.day
        last_day = calendar.monthrange(target.year, target.month)[1]
        return target.day == min(desired_day, last_day)

    return False


def generate_tasks_for_rule(
    db: Session,
    actor: User,
    rule_id: uuid.UUID,
    from_date: date,
    to_date: date,
) -> tuple[int, int, list[Task]]:
    rule = db.get(TaskRecurrenceRule, rule_id)
    if rule is None or rule.organization_id != actor.organization_id:
        raise NotFoundError("Recurrence rule not found.")
    _assert_write_scope(actor, rule.branch_id, rule.department_id)
    if not rule.is_active:
        raise BadRequestError("Cannot generate tasks from an inactive recurrence rule.")

    existing_dates = set(
        db.scalars(
            select(Task.occurrence_date).where(
                Task.recurrence_rule_id == rule.id,
                Task.occurrence_date.is_not(None),
                Task.occurrence_date >= from_date,
                Task.occurrence_date <= to_date,
            )
        ).all()
    )

    created_tasks: list[Task] = []
    skipped_count = 0
    cursor = from_date
    while cursor <= to_date:
        if _matches_rule_on_date(rule, cursor):
            if cursor in existing_dates:
                skipped_count += 1
            else:
                task = Task(
                    organization_id=rule.organization_id,
                    task_code=_generate_task_code(),
                    title=rule.title,
                    description=rule.description,
                    branch_id=rule.branch_id,
                    department_id=rule.department_id,
                    assigned_employee_id=rule.assigned_employee_id,
                    session_id=rule.session_id,
                    recurrence_rule_id=rule.id,
                    occurrence_date=cursor,
                    priority=rule.priority,
                    status=TaskStatus.PENDING.value,
                    start_date=cursor,
                    due_date=cursor,
                    due_time=rule.due_time,
                    created_by_user_id=actor.id,
                )
                db.add(task)
                db.flush()
                log_task_activity(
                    db,
                    task.id,
                    TaskActivityType.TASK_CREATED,
                    f"Recurring task generated for {cursor} from rule '{rule.title}'.",
                    actor.id,
                )
                if rule.assigned_employee_id is not None:
                    record_assignment(
                        db,
                        task,
                        rule.assigned_employee_id,
                        actor.id,
                        "Generated from recurrence rule",
                    )
                    log_task_activity(
                        db,
                        task.id,
                        TaskActivityType.TASK_ASSIGNED,
                        "Automatically assigned from recurrence schedule.",
                        actor.id,
                    )
                created_tasks.append(task)
                existing_dates.add(cursor)
        cursor += timedelta(days=1)

    audit_service.record_audit(
        db,
        event_type="recurrence_rule.generated_tasks",
        entity_type="recurrence_rule",
        entity_id=rule.id,
        actor=actor,
        branch_id=rule.branch_id,
        department_id=rule.department_id,
        description=f"Generated {len(created_tasks)} tasks ({skipped_count} skipped) from recurrence rule {rule.title}",
        changes={
            "from_date": str(from_date),
            "to_date": str(to_date),
            "created_count": len(created_tasks),
            "skipped_count": skipped_count,
        },
    )

    db.commit()
    for t in created_tasks:
        db.refresh(t)
    return len(created_tasks), skipped_count, created_tasks
