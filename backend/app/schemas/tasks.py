from __future__ import annotations

from datetime import date, datetime, time
import uuid

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app.models.task import (
    AssignmentType,
    RecurrenceFrequency,
    SubmissionReviewStatus,
    TaskActivityType,
    TaskPriority,
    TaskStatus,
)
from app.schemas.organization import BranchRef, DepartmentRef, EmployeeRef


def _clean_opt(v: str | None) -> str | None:
    if v is None:
        return None
    s = v.strip()
    return s or None


# --- Task Session Schemas ---


class TaskSessionRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    start_time: time | None = None
    end_time: time | None = None
    is_active: bool


class TaskSessionCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=100)
    start_time: time | None = None
    end_time: time | None = None
    display_order: int = Field(default=0, ge=0, le=1000)
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def validate_times(self) -> "TaskSessionCreate":
        if (self.start_time is None) != (self.end_time is None):
            raise ValueError("Provide both start_time and end_time, or leave both empty for Anytime.")
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time.")
        return self


class TaskSessionUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=40)
    name: str | None = Field(default=None, min_length=2, max_length=100)
    start_time: time | None = None
    end_time: time | None = None
    clear_times: bool = False
    display_order: int | None = Field(default=None, ge=0, le=1000)
    is_active: bool | None = None

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str | None) -> str | None:
        return v.strip().upper() if v is not None else None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None


class TaskSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    start_time: time | None
    end_time: time | None
    display_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Task Assignment History ---


class ActorRef(BaseModel):
    """Lightweight user identity reference for task updates and activity logs."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str


class TaskAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_id: uuid.UUID
    employee: EmployeeRef
    previous_employee_id: uuid.UUID | None = None
    previous_employee: EmployeeRef | None = None
    assigned_by_user_id: uuid.UUID | None
    assigned_by_user: ActorRef | None = None
    assignment_type: AssignmentType
    assigned_at: datetime
    is_current: bool
    reason: str | None = None
    notes: str | None


class TaskProgressUpdateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    progress_percent: int
    notes: str
    created_by_user_id: uuid.UUID | None
    created_by_user: ActorRef | None = None
    created_at: datetime


class TaskAttachmentOut(BaseModel):
    """Public metadata for an uploaded evidence attachment (never exposes server paths)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    submission_id: uuid.UUID | None
    original_filename: str
    content_type: str
    file_size_bytes: int
    uploaded_by_user_id: uuid.UUID | None
    uploaded_by_user: ActorRef | None = None
    created_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def download_url(self) -> str:
        return f"/api/v1/attachments/{self.id}/download"


class TaskSubmissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    submission_number: int
    submitted_by_user_id: uuid.UUID | None
    submitted_by_user: ActorRef | None = None
    submitted_by_employee_id: uuid.UUID | None
    submitted_by_employee: EmployeeRef | None = None
    submitted_at: datetime
    submission_notes: str | None
    review_status: SubmissionReviewStatus
    reviewed_by_user_id: uuid.UUID | None
    reviewed_by_user: ActorRef | None = None
    reviewed_at: datetime | None
    review_remarks: str | None
    attachments: list[TaskAttachmentOut] = Field(default_factory=list)


class TaskActivityLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    activity_type: TaskActivityType
    description: str
    actor_user_id: uuid.UUID | None
    actor_user: ActorRef | None = None
    created_at: datetime


# --- Task Schemas ---


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    branch_id: uuid.UUID
    department_id: uuid.UUID | None = None
    assigned_employee_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    start_date: date
    due_date: date
    due_time: time | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        return v.strip()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _clean_opt(v)

    @model_validator(mode="after")
    def validate_dates(self) -> "TaskCreate":
        if self.due_date < self.start_date:
            raise ValueError("due_date cannot be earlier than start_date.")
        return self


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    clear_department: bool = False
    assigned_employee_id: uuid.UUID | None = None
    clear_assigned_employee: bool = False
    session_id: uuid.UUID | None = None
    clear_session: bool = False
    priority: TaskPriority | None = None
    start_date: date | None = None
    due_date: date | None = None
    due_time: time | None = None
    assignment_notes: str | None = Field(default=None, max_length=500)

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None

    @field_validator("description", "assignment_notes")
    @classmethod
    def clean_opt_fields(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class TaskStatusUpdate(BaseModel):
    status: TaskStatus
    completion_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("completion_notes")
    @classmethod
    def clean_notes(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class TaskArchiveRequest(BaseModel):
    is_archived: bool = True


class TaskProgressCreate(BaseModel):
    progress_percent: int = Field(ge=0, le=100)
    notes: str = Field(min_length=1, max_length=2000)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Execution notes cannot be empty.")
        return cleaned


class TaskDelegateRequest(BaseModel):
    target_employee_id: uuid.UUID
    reason: str = Field(min_length=3, max_length=1000)
    assignment_type: AssignmentType = AssignmentType.DELEGATED
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Delegation reason must be at least 3 characters.")
        return cleaned

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class TaskSubmitRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class TaskRejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Rejection reason must be at least 3 characters.")
        return cleaned


class TaskApproveRequest(BaseModel):
    remarks: str | None = Field(default=None, max_length=2000)

    @field_validator("remarks")
    @classmethod
    def clean_remarks(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_code: str
    title: str
    description: str | None
    branch_id: uuid.UUID
    department_id: uuid.UUID | None
    assigned_employee_id: uuid.UUID | None
    session_id: uuid.UUID | None
    recurrence_rule_id: uuid.UUID | None
    occurrence_date: date | None
    priority: TaskPriority
    status: TaskStatus
    progress_percent: int = 0
    is_delegated: bool = False
    start_date: date
    due_date: date
    due_time: time | None
    is_archived: bool
    started_at: datetime | None = None
    submitted_at: datetime | None
    verified_at: datetime | None
    rejected_at: datetime | None = None
    rejection_reason: str | None = None
    completion_notes: str | None
    created_at: datetime
    updated_at: datetime
    branch: BranchRef
    department: DepartmentRef | None = None
    assigned_employee: EmployeeRef | None = None
    session: TaskSessionRef | None = None
    assignments: list[TaskAssignmentOut] = Field(default_factory=list)
    progress_updates: list[TaskProgressUpdateOut] = Field(default_factory=list)
    submissions: list[TaskSubmissionOut] = Field(default_factory=list)
    activity_logs: list[TaskActivityLogOut] = Field(default_factory=list)
    attachments: list[TaskAttachmentOut] = Field(default_factory=list)


# --- Task Recurrence Schemas ---


class RecurrenceRuleCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    branch_id: uuid.UUID
    department_id: uuid.UUID | None = None
    assigned_employee_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    frequency: RecurrenceFrequency
    interval_value: int = Field(default=1, ge=1, le=30)
    days_of_week: list[int] | None = None
    day_of_month: int | None = Field(default=None, ge=1, le=31)
    due_time: time | None = None
    start_date: date
    end_date: date | None = None
    is_active: bool = True

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        return v.strip()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _clean_opt(v)

    @model_validator(mode="after")
    def validate_rule(self) -> "RecurrenceRuleCreate":
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date.")
        if self.days_of_week is not None:
            for d in self.days_of_week:
                if d < 1 or d > 7:
                    raise ValueError("days_of_week values must be ISO weekdays between 1 (Mon) and 7 (Sun).")
        return self


class RecurrenceRuleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    assigned_employee_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    priority: TaskPriority | None = None
    frequency: RecurrenceFrequency | None = None
    interval_value: int | None = Field(default=None, ge=1, le=30)
    days_of_week: list[int] | None = None
    day_of_month: int | None = Field(default=None, ge=1, le=31)
    due_time: time | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None


class RecurrenceRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str | None
    branch_id: uuid.UUID
    department_id: uuid.UUID | None
    assigned_employee_id: uuid.UUID | None
    session_id: uuid.UUID | None
    priority: TaskPriority
    frequency: RecurrenceFrequency
    interval_value: int
    days_of_week: str | None
    day_of_month: int | None
    due_time: time | None
    start_date: date
    end_date: date | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    branch: BranchRef
    department: DepartmentRef | None = None
    assigned_employee: EmployeeRef | None = None
    session: TaskSessionRef | None = None


class RecurrenceGenerateRequest(BaseModel):
    from_date: date
    to_date: date

    @model_validator(mode="after")
    def validate_range(self) -> "RecurrenceGenerateRequest":
        if self.to_date < self.from_date:
            raise ValueError("to_date cannot be earlier than from_date.")
        if (self.to_date - self.from_date).days > 90:
            raise ValueError("Generation window cannot exceed 90 days per request.")
        return self


class RecurrenceGenerateResponse(BaseModel):
    created_count: int
    skipped_count: int
    created_tasks: list[TaskOut]
