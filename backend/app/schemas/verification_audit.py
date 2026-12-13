from __future__ import annotations

from datetime import datetime
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.task import SubmissionReviewStatus, TaskPriority, TaskStatus
from app.schemas.organization import BranchRef, DepartmentRef, EmployeeRef
from app.schemas.tasks import ActorRef, TaskAttachmentOut


class VerificationQueueItemOut(BaseModel):
    task_id: uuid.UUID
    task_code: str
    title: str
    priority: TaskPriority
    status: TaskStatus
    due_date: str
    submitted_at: datetime | None
    submission_number: int
    attachment_count: int
    branch: BranchRef
    department: DepartmentRef | None = None
    assigned_employee: EmployeeRef | None = None


class VerificationHistoryItemOut(BaseModel):
    submission_id: uuid.UUID
    task_id: uuid.UUID
    task_code: str
    task_title: str
    task_status: TaskStatus
    task_is_archived: bool
    submission_number: int
    submitted_at: datetime
    submission_notes: str | None
    review_status: SubmissionReviewStatus
    reviewed_at: datetime | None
    review_remarks: str | None
    branch: BranchRef
    department: DepartmentRef | None = None
    assigned_employee: EmployeeRef | None = None
    submitted_by_user: ActorRef | None = None
    reviewed_by_user: ActorRef | None = None
    attachments: list[TaskAttachmentOut] = Field(default_factory=list)


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: str
    entity_type: str
    entity_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    actor_email: str | None
    actor_name: str | None
    branch_id: uuid.UUID | None
    department_id: uuid.UUID | None
    branch: BranchRef | None = None
    department: DepartmentRef | None = None
    description: str
    changes_json: dict[str, Any] | None = None
    created_at: datetime
