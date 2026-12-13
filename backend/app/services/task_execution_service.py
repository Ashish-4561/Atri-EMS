from __future__ import annotations

from datetime import datetime, timezone
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.role import RoleCode
from app.models.task import (
    AssignmentType,
    SubmissionReviewStatus,
    Task,
    TaskActivityLog,
    TaskActivityType,
    TaskAssignment,
    TaskProgressUpdate,
    TaskStatus,
    TaskSubmission,
)
from app.models.user import User
from app.schemas.tasks import (
    TaskApproveRequest,
    TaskDelegateRequest,
    TaskProgressCreate,
    TaskRejectRequest,
    TaskSubmitRequest,
)
from app.models.attachment import TaskSubmissionAttachment
from app.models.automation import NotificationCategory, NotificationType
from app.services import audit_service, notification_service
from app.services.errors import BadRequestError, ForbiddenError, NotFoundError
from app.services.task_service import (
    _assert_read_scope,
    _assert_write_scope,
    get_task,
    log_task_activity,
    record_assignment,
)


def _assert_execution_actor(actor: User, task: Task) -> None:
    """Ensure actor is either the currently assigned employee or an authorized manager in scope."""
    if actor.role.code == RoleCode.EMPLOYEE.value:
        if actor.employee is None or task.assigned_employee_id != actor.employee.id:
            raise ForbiddenError("You can only execute tasks assigned to you.")
        return
    _assert_write_scope(actor, task.branch_id, task.department_id)


def start_task(db: Session, actor: User, task_id: uuid.UUID) -> Task:
    task = get_task(db, actor, task_id)
    _assert_execution_actor(actor, task)

    if task.status in (
        TaskStatus.APPROVED.value,
        TaskStatus.CANCELLED.value,
        TaskStatus.SUBMITTED_FOR_VERIFICATION.value,
    ):
        raise BadRequestError(f"Cannot start a task in '{task.status}' status.")

    if task.status == TaskStatus.IN_PROGRESS.value:
        return task

    now = datetime.now(timezone.utc)
    previous_status = task.status
    task.status = TaskStatus.IN_PROGRESS.value
    if task.started_at is None:
        task.started_at = now

    log_task_activity(
        db,
        task.id,
        TaskActivityType.TASK_STARTED,
        f"Task started (moved from {previous_status} to in_progress).",
        actor.id,
    )
    audit_service.record_audit(
        db,
        event_type="task.started",
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Started execution on task {task.task_code} ({task.title})",
        changes={"before": {"status": previous_status}, "after": {"status": task.status}},
    )
    db.commit()
    db.refresh(task)
    return task


def add_progress_update(
    db: Session,
    actor: User,
    task_id: uuid.UUID,
    payload: TaskProgressCreate,
) -> Task:
    task = get_task(db, actor, task_id)
    _assert_execution_actor(actor, task)

    if task.status in (
        TaskStatus.APPROVED.value,
        TaskStatus.CANCELLED.value,
        TaskStatus.SUBMITTED_FOR_VERIFICATION.value,
    ):
        raise BadRequestError(
            f"Cannot add progress updates while task is '{task.status}'."
        )

    now = datetime.now(timezone.utc)
    previous_progress = task.progress_percent
    task.progress_percent = payload.progress_percent
    if task.status == TaskStatus.PENDING.value:
        task.status = TaskStatus.IN_PROGRESS.value
        if task.started_at is None:
            task.started_at = now
        log_task_activity(
            db,
            task.id,
            TaskActivityType.TASK_STARTED,
            "Task execution started alongside progress update.",
            actor.id,
        )

    db.add(
        TaskProgressUpdate(
            task_id=task.id,
            progress_percent=payload.progress_percent,
            notes=payload.notes,
            created_by_user_id=actor.id,
        )
    )

    if payload.progress_percent != previous_progress:
        log_task_activity(
            db,
            task.id,
            TaskActivityType.PROGRESS_UPDATED,
            f"Progress updated from {previous_progress}% to {payload.progress_percent}%: {payload.notes}",
            actor.id,
        )
    else:
        log_task_activity(
            db,
            task.id,
            TaskActivityType.NOTE_ADDED,
            f"Execution note added ({payload.progress_percent}%): {payload.notes}",
            actor.id,
        )

    audit_service.record_audit(
        db,
        event_type="task.progress_updated",
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Updated progress on {task.task_code} to {payload.progress_percent}%",
        changes={
            "before": {"progress_percent": previous_progress},
            "after": {"progress_percent": payload.progress_percent, "notes": payload.notes},
        },
    )

    db.commit()
    db.refresh(task)
    return task


def submit_task_for_verification(
    db: Session,
    actor: User,
    task_id: uuid.UUID,
    payload: TaskSubmitRequest,
) -> Task:
    task = get_task(db, actor, task_id)
    _assert_execution_actor(actor, task)

    if task.status in (
        TaskStatus.SUBMITTED_FOR_VERIFICATION.value,
        TaskStatus.APPROVED.value,
        TaskStatus.CANCELLED.value,
    ):
        raise BadRequestError(
            f"Task cannot be submitted while in '{task.status}' status."
        )

    now = datetime.now(timezone.utc)
    prev_max = db.scalar(
        select(func.coalesce(func.max(TaskSubmission.submission_number), 0)).where(
            TaskSubmission.task_id == task.id
        )
    )
    next_number = int(prev_max or 0) + 1
    is_resubmission = next_number > 1 or task.status == TaskStatus.REJECTED.value

    submission = TaskSubmission(
        task_id=task.id,
        submission_number=next_number,
        submitted_by_user_id=actor.id,
        submitted_by_employee_id=actor.employee.id if actor.employee else task.assigned_employee_id,
        submitted_at=now,
        submission_notes=payload.notes,
        review_status=SubmissionReviewStatus.PENDING_REVIEW.value,
    )
    db.add(submission)
    db.flush()

    pending_attachments = list(
        db.scalars(
            select(TaskSubmissionAttachment).where(
                TaskSubmissionAttachment.task_id == task.id,
                TaskSubmissionAttachment.submission_id.is_(None),
            )
        )
        .unique()
        .all()
    )
    for attachment in pending_attachments:
        attachment.submission_id = submission.id

    previous_status = task.status
    task.status = TaskStatus.SUBMITTED_FOR_VERIFICATION.value
    task.submitted_at = now
    task.submitted_by_user_id = actor.id
    if payload.notes is not None:
        task.completion_notes = payload.notes

    activity_type = (
        TaskActivityType.TASK_RESUBMITTED if is_resubmission else TaskActivityType.TASK_SUBMITTED
    )
    note_suffix = f" Notes: {payload.notes}" if payload.notes else ""
    log_task_activity(
        db,
        task.id,
        activity_type,
        f"Submission #{next_number} sent for verification.{note_suffix}",
        actor.id,
    )
    audit_service.record_audit(
        db,
        event_type="task.resubmitted" if is_resubmission else "task.submitted",
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Submitted task {task.task_code} (Submission #{next_number}) for verification",
        changes={
            "before": {"status": previous_status},
            "after": {
                "status": task.status,
                "submission_id": str(submission.id),
                "submission_number": next_number,
                "attachment_count": len(pending_attachments),
            },
        },
    )

    mgr_ids = notification_service.resolve_scoped_manager_user_ids(
        db,
        organization_id=task.organization_id,
        branch_id=task.branch_id,
        department_id=task.department_id,
        exclude_user_id=actor.id,
    )
    sub_ntype = (
        NotificationType.TASK_RESUBMITTED if is_resubmission else NotificationType.TASK_SUBMITTED
    )
    for mid in mgr_ids:
        notification_service.notify_user(
            db,
            recipient_user_id=mid,
            notification_type=sub_ntype,
            category=NotificationCategory.VERIFICATION,
            title=f"Verification Requested: {task.title}",
            message=f"{actor.full_name} sent Submission #{next_number} for {task.task_code}.",
            entity_type="task",
            entity_id=task.id,
        )

    db.commit()
    db.refresh(task)
    return task


def delegate_task(
    db: Session,
    actor: User,
    task_id: uuid.UUID,
    payload: TaskDelegateRequest,
) -> Task:
    if actor.role.code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees are not authorized to delegate tasks.")

    task = get_task(db, actor, task_id)
    _assert_write_scope(actor, task.branch_id, task.department_id)

    if task.status in (TaskStatus.APPROVED.value, TaskStatus.CANCELLED.value):
        raise BadRequestError(f"Cannot delegate a task that is already '{task.status}'.")

    target_emp = db.get(Employee, payload.target_employee_id)
    if target_emp is None or target_emp.organization_id != actor.organization_id:
        raise NotFoundError("Selected target employee not found.")
    if not target_emp.is_active:
        raise BadRequestError("Cannot delegate a task to an inactive employee.")
    if target_emp.branch_id != task.branch_id:
        raise BadRequestError("Target employee must belong to the task's branch.")
    if task.department_id is not None and target_emp.department_id != task.department_id:
        raise BadRequestError("Target employee must belong to the task's department.")
    if (
        actor.role.code == RoleCode.DEPARTMENT_MANAGER.value
        and actor.employee is not None
        and target_emp.department_id != actor.employee.department_id
    ):
        raise ForbiddenError("Department Managers can only delegate within their department.")

    if task.assigned_employee_id == target_emp.id:
        raise BadRequestError("Task is already assigned to this employee.")

    previous_emp_id = task.assigned_employee_id
    previous_emp_name = (
        task.assigned_employee.full_name if task.assigned_employee is not None else "Unassigned"
    )

    record_assignment(
        db,
        task,
        employee_id=target_emp.id,
        assigned_by_user_id=actor.id,
        previous_employee_id=previous_emp_id,
        assignment_type=payload.assignment_type,
        reason=payload.reason,
        notes=payload.notes,
    )

    task.assigned_employee_id = target_emp.id
    if payload.assignment_type == AssignmentType.DELEGATED:
        task.is_delegated = True

    act_type = (
        TaskActivityType.TASK_DELEGATED
        if payload.assignment_type == AssignmentType.DELEGATED
        else TaskActivityType.TASK_REASSIGNED
    )
    verb = "delegated" if payload.assignment_type == AssignmentType.DELEGATED else "reassigned"
    log_task_activity(
        db,
        task.id,
        act_type,
        f"Task {verb} from {previous_emp_name} to {target_emp.full_name} ({target_emp.employee_code}). Reason: {payload.reason}",
        actor.id,
    )
    audit_service.record_audit(
        db,
        event_type=(
            "task.delegated"
            if payload.assignment_type == AssignmentType.DELEGATED
            else "task.reassigned"
        ),
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Task {task.task_code} {verb} to {target_emp.full_name}",
        changes={
            "before": {
                "assigned_employee_id": str(previous_emp_id) if previous_emp_id else None
            },
            "after": {
                "assigned_employee_id": str(target_emp.id),
                "assignment_type": payload.assignment_type.value,
                "reason": payload.reason,
            },
        },
    )

    target_uid = notification_service.resolve_user_id_for_employee(db, target_emp.id)
    if target_uid is not None and target_uid != actor.id:
        notification_service.notify_user(
            db,
            recipient_user_id=target_uid,
            notification_type=(
                NotificationType.TASK_DELEGATED
                if payload.assignment_type == AssignmentType.DELEGATED
                else NotificationType.TASK_REASSIGNED
            ),
            category=NotificationCategory.TASKS,
            title=f"Task {verb.title()} to You: {task.title}",
            message=f"{actor.full_name} {verb} {task.task_code} to you. Reason: {payload.reason}",
            entity_type="task",
            entity_id=task.id,
            email_template_key="task_assigned",
        )

    db.commit()
    db.refresh(task)
    return task


def _latest_pending_submission(db: Session, task_id: uuid.UUID) -> TaskSubmission | None:
    return db.scalar(
        select(TaskSubmission)
        .where(
            TaskSubmission.task_id == task_id,
            TaskSubmission.review_status == SubmissionReviewStatus.PENDING_REVIEW.value,
        )
        .order_by(TaskSubmission.submission_number.desc())
    )


def reject_task(
    db: Session,
    actor: User,
    task_id: uuid.UUID,
    payload: TaskRejectRequest,
) -> Task:
    if actor.role.code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees cannot reject tasks.")

    task = get_task(db, actor, task_id)
    _assert_write_scope(actor, task.branch_id, task.department_id)

    if (
        task.submitted_by_user_id == actor.id
        or (actor.employee is not None and task.assigned_employee_id == actor.employee.id)
    ):
        raise ForbiddenError("Reviewers cannot reject their own submitted task.")

    if task.status != TaskStatus.SUBMITTED_FOR_VERIFICATION.value:
        raise BadRequestError("Only tasks submitted for verification can be rejected.")

    previous_status = task.status
    now = datetime.now(timezone.utc)
    submission = _latest_pending_submission(db, task.id)
    if submission is not None:
        submission.review_status = SubmissionReviewStatus.REJECTED.value
        submission.reviewed_by_user_id = actor.id
        submission.reviewed_at = now
        submission.review_remarks = payload.reason

    task.status = TaskStatus.REJECTED.value
    task.rejected_at = now
    task.rejected_by_user_id = actor.id
    task.rejection_reason = payload.reason

    log_task_activity(
        db,
        task.id,
        TaskActivityType.TASK_REJECTED,
        f"Submission rejected: {payload.reason}",
        actor.id,
    )
    audit_service.record_audit(
        db,
        event_type="task.rejected",
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Rejected submission for task {task.task_code}: {payload.reason}",
        changes={
            "before": {"status": previous_status},
            "after": {
                "status": task.status,
                "submission_id": str(submission.id) if submission else None,
                "submission_number": submission.submission_number if submission else None,
                "reason": payload.reason,
            },
        },
    )

    target_uid = (
        notification_service.resolve_user_id_for_employee(db, task.assigned_employee_id)
        or task.submitted_by_user_id
    )
    if target_uid is not None and target_uid != actor.id:
        notification_service.notify_user(
            db,
            recipient_user_id=target_uid,
            notification_type=NotificationType.TASK_REJECTED,
            category=NotificationCategory.VERIFICATION,
            title=f"Submission Rejected: {task.title}",
            message=f"{actor.full_name} rejected {task.task_code}: {payload.reason}",
            entity_type="task",
            entity_id=task.id,
            is_mandatory=True,
            email_template_key="task_rejected",
        )

    db.commit()
    db.refresh(task)
    return task


def approve_task(
    db: Session,
    actor: User,
    task_id: uuid.UUID,
    payload: TaskApproveRequest,
) -> Task:
    if actor.role.code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees cannot approve tasks.")

    task = get_task(db, actor, task_id)
    _assert_write_scope(actor, task.branch_id, task.department_id)

    if (
        task.submitted_by_user_id == actor.id
        or (actor.employee is not None and task.assigned_employee_id == actor.employee.id)
    ):
        raise ForbiddenError("Reviewers cannot approve their own work.")

    if task.status != TaskStatus.SUBMITTED_FOR_VERIFICATION.value:
        raise BadRequestError("Only tasks submitted for verification can be approved.")

    previous_status = task.status
    now = datetime.now(timezone.utc)
    submission = _latest_pending_submission(db, task.id)
    if submission is not None:
        submission.review_status = SubmissionReviewStatus.APPROVED.value
        submission.reviewed_by_user_id = actor.id
        submission.reviewed_at = now
        submission.review_remarks = payload.remarks

    task.status = TaskStatus.APPROVED.value
    task.verified_at = now
    task.verified_by_user_id = actor.id
    task.progress_percent = 100

    remark_suffix = f" Remarks: {payload.remarks}" if payload.remarks else ""
    log_task_activity(
        db,
        task.id,
        TaskActivityType.TASK_APPROVED,
        f"Task approved and verified.{remark_suffix}",
        actor.id,
    )
    audit_service.record_audit(
        db,
        event_type="task.approved",
        entity_type="task",
        entity_id=task.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Approved task {task.task_code}.{remark_suffix}",
        changes={
            "before": {"status": previous_status},
            "after": {
                "status": task.status,
                "submission_id": str(submission.id) if submission else None,
                "submission_number": submission.submission_number if submission else None,
                "remarks": payload.remarks,
            },
        },
    )

    target_uid = (
        notification_service.resolve_user_id_for_employee(db, task.assigned_employee_id)
        or task.submitted_by_user_id
    )
    if target_uid is not None and target_uid != actor.id:
        notification_service.notify_user(
            db,
            recipient_user_id=target_uid,
            notification_type=NotificationType.TASK_APPROVED,
            category=NotificationCategory.VERIFICATION,
            title=f"Task Approved: {task.title}",
            message=f"{actor.full_name} approved {task.task_code}.{remark_suffix}",
            entity_type="task",
            entity_id=task.id,
            email_template_key="task_approved",
        )

    db.commit()
    db.refresh(task)
    return task


def list_task_activities(
    db: Session,
    actor: User,
    task_id: uuid.UUID,
) -> list[TaskActivityLog]:
    task = db.get(Task, task_id)
    if task is None or task.organization_id != actor.organization_id:
        raise NotFoundError("Task not found.")
    _assert_read_scope(actor, task)
    return list(
        db.scalars(
            select(TaskActivityLog)
            .where(TaskActivityLog.task_id == task.id)
            .order_by(TaskActivityLog.created_at.desc())
        )
        .unique()
        .all()
    )
