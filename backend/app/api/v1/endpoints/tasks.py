from __future__ import annotations

from datetime import date
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.task import TaskPriority, TaskStatus
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.tasks import (
    RecurrenceGenerateRequest,
    RecurrenceGenerateResponse,
    RecurrenceRuleCreate,
    RecurrenceRuleOut,
    RecurrenceRuleUpdate,
    TaskActivityLogOut,
    TaskApproveRequest,
    TaskArchiveRequest,
    TaskCreate,
    TaskDelegateRequest,
    TaskOut,
    TaskProgressCreate,
    TaskRejectRequest,
    TaskStatusUpdate,
    TaskSubmitRequest,
    TaskUpdate,
)
from app.services import task_execution_service, task_service

router = APIRouter(tags=["Tasks"])

_TASK_MANAGER_ROLES = (
    RoleCode.SUPER_ADMIN,
    RoleCode.ADMIN,
    RoleCode.BRANCH_MANAGER,
    RoleCode.DEPARTMENT_MANAGER,
)


@router.get("/tasks", response_model=PaginatedResponse[TaskOut])
def list_tasks(
    search: str | None = Query(default=None, max_length=150),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    assigned_employee_id: uuid.UUID | None = Query(default=None),
    session_id: uuid.UUID | None = Query(default=None),
    priority: TaskPriority | None = Query(default=None),
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    due_date: date | None = Query(default=None),
    due_from: date | None = Query(default=None),
    due_to: date | None = Query(default=None),
    is_archived: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TaskOut]:
    items, total, total_pages = task_service.list_tasks(
        db,
        current_user,
        search=search,
        branch_id=branch_id,
        department_id=department_id,
        assigned_employee_id=assigned_employee_id,
        session_id=session_id,
        priority=priority,
        status=status_filter,
        due_date=due_date,
        due_from=due_from,
        due_to=due_to,
        is_archived=is_archived,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[TaskOut.model_validate(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_service.get_task(db, current_user, task_id)
    return TaskOut.model_validate(task)


@router.post("/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    current_user: User = Depends(require_roles(*_TASK_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_service.create_task(db, current_user, payload)
    return TaskOut.model_validate(task)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(
    task_id: uuid.UUID,
    payload: TaskUpdate,
    current_user: User = Depends(require_roles(*_TASK_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_service.update_task(db, current_user, task_id, payload)
    return TaskOut.model_validate(task)


@router.patch("/tasks/{task_id}/status", response_model=TaskOut)
def update_task_status(
    task_id: uuid.UUID,
    payload: TaskStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_service.update_task_status(db, current_user, task_id, payload)
    return TaskOut.model_validate(task)


@router.post("/tasks/{task_id}/archive", response_model=TaskOut)
def archive_task(
    task_id: uuid.UUID,
    payload: TaskArchiveRequest,
    current_user: User = Depends(require_roles(*_TASK_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_service.archive_task(db, current_user, task_id, payload.is_archived)
    return TaskOut.model_validate(task)


# --- Phase 4: Task Execution, Delegation, Submission & Activity Timeline ---


@router.post("/tasks/{task_id}/start", response_model=TaskOut)
def start_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_execution_service.start_task(db, current_user, task_id)
    return TaskOut.model_validate(task)


@router.post("/tasks/{task_id}/progress", response_model=TaskOut)
def add_task_progress(
    task_id: uuid.UUID,
    payload: TaskProgressCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_execution_service.add_progress_update(db, current_user, task_id, payload)
    return TaskOut.model_validate(task)


@router.post("/tasks/{task_id}/submit", response_model=TaskOut)
def submit_task(
    task_id: uuid.UUID,
    payload: TaskSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_execution_service.submit_task_for_verification(db, current_user, task_id, payload)
    return TaskOut.model_validate(task)


@router.post("/tasks/{task_id}/delegate", response_model=TaskOut)
def delegate_task(
    task_id: uuid.UUID,
    payload: TaskDelegateRequest,
    current_user: User = Depends(require_roles(*_TASK_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_execution_service.delegate_task(db, current_user, task_id, payload)
    return TaskOut.model_validate(task)


@router.post("/tasks/{task_id}/reject", response_model=TaskOut)
def reject_task(
    task_id: uuid.UUID,
    payload: TaskRejectRequest,
    current_user: User = Depends(require_roles(*_TASK_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_execution_service.reject_task(db, current_user, task_id, payload)
    return TaskOut.model_validate(task)


@router.post("/tasks/{task_id}/approve", response_model=TaskOut)
def approve_task(
    task_id: uuid.UUID,
    payload: TaskApproveRequest,
    current_user: User = Depends(require_roles(*_TASK_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> TaskOut:
    task = task_execution_service.approve_task(db, current_user, task_id, payload)
    return TaskOut.model_validate(task)


@router.get("/tasks/{task_id}/activities", response_model=list[TaskActivityLogOut])
def get_task_activities(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskActivityLogOut]:
    logs = task_execution_service.list_task_activities(db, current_user, task_id)
    return [TaskActivityLogOut.model_validate(item) for item in logs]


# --- Recurrence Rules ---


@router.get("/task-recurrences", response_model=PaginatedResponse[RecurrenceRuleOut])
def list_recurrences(
    branch_id: uuid.UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[RecurrenceRuleOut]:
    items, total, total_pages = task_service.list_recurrence_rules(
        db,
        current_user,
        branch_id=branch_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[RecurrenceRuleOut.model_validate(r) for r in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post(
    "/task-recurrences",
    response_model=RecurrenceRuleOut,
    status_code=status.HTTP_201_CREATED,
)
def create_recurrence(
    payload: RecurrenceRuleCreate,
    current_user: User = Depends(require_roles(*_TASK_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> RecurrenceRuleOut:
    rule = task_service.create_recurrence_rule(db, current_user, payload)
    return RecurrenceRuleOut.model_validate(rule)


@router.patch("/task-recurrences/{rule_id}", response_model=RecurrenceRuleOut)
def update_recurrence(
    rule_id: uuid.UUID,
    payload: RecurrenceRuleUpdate,
    current_user: User = Depends(require_roles(*_TASK_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> RecurrenceRuleOut:
    rule = task_service.update_recurrence_rule(db, current_user, rule_id, payload)
    return RecurrenceRuleOut.model_validate(rule)


@router.post("/task-recurrences/{rule_id}/generate", response_model=RecurrenceGenerateResponse)
def generate_recurring_tasks(
    rule_id: uuid.UUID,
    payload: RecurrenceGenerateRequest,
    current_user: User = Depends(require_roles(*_TASK_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> RecurrenceGenerateResponse:
    created_count, skipped_count, created = task_service.generate_tasks_for_rule(
        db,
        current_user,
        rule_id,
        payload.from_date,
        payload.to_date,
    )
    return RecurrenceGenerateResponse(
        created_count=created_count,
        skipped_count=skipped_count,
        created_tasks=[TaskOut.model_validate(t) for t in created],
    )
