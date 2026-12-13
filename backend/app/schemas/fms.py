from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app.models.fms import FmsFlowCategory, FmsFlowStatus, FmsFormFieldType, FmsStageStatus
from app.models.role import RoleCode
from app.models.task import TaskPriority
from app.schemas.organization import BranchRef, DepartmentRef, EmployeeRef
from app.schemas.tasks import ActorRef

_FIELD_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,60}$")


def _clean_opt(v: str | None) -> str | None:
    if v is None:
        return None
    s = v.strip()
    return s or None


class FmsFormFieldSchema(BaseModel):
    key: str = Field(min_length=1, max_length=60)
    label: str = Field(min_length=1, max_length=120)
    field_type: FmsFormFieldType = FmsFormFieldType.TEXT
    required: bool = False
    options: list[str] = Field(default_factory=list)

    @field_validator("key")
    @classmethod
    def validate_key(cls, v: str) -> str:
        cleaned = v.strip().lower().replace(" ", "_")
        if not _FIELD_KEY_RE.match(cleaned):
            raise ValueError(
                "Form field key must start with a lowercase letter and contain only a-z, 0-9, or _."
            )
        return cleaned

    @field_validator("label")
    @classmethod
    def clean_label(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Form field label cannot be empty.")
        return s

    @model_validator(mode="after")
    def validate_dropdown_options(self) -> "FmsFormFieldSchema":
        if self.field_type == FmsFormFieldType.DROPDOWN:
            cleaned = [opt.strip() for opt in self.options if opt.strip()]
            if not cleaned:
                raise ValueError("Dropdown form fields require at least one non-empty option.")
            self.options = cleaned
        return self


class FmsStageTemplatePayload(BaseModel):
    step_order: int = Field(ge=1, le=50)
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    owner_role_code: RoleCode | None = None
    department_id: uuid.UUID | None = None
    sla_hours: int = Field(default=24, ge=1, le=2400)
    requires_evidence: bool = False
    form_fields_json: list[FmsFormFieldSchema] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class FmsFlowTemplateCreate(BaseModel):
    code: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=200)
    category: FmsFlowCategory = FmsFlowCategory.GENERAL
    description: str | None = Field(default=None, max_length=2000)
    branch_id: uuid.UUID | None = None
    is_active: bool = True
    stages: list[FmsStageTemplatePayload] = Field(min_length=1, max_length=30)

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        return v.strip().upper().replace(" ", "-")

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class FmsFlowTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    category: FmsFlowCategory | None = None
    description: str | None = Field(default=None, max_length=2000)
    branch_id: uuid.UUID | None = None
    clear_branch: bool = False
    is_active: bool | None = None
    stages: list[FmsStageTemplatePayload] | None = Field(default=None, min_length=1, max_length=30)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None


class FmsStageTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    template_id: uuid.UUID
    step_order: int
    name: str
    description: str | None
    owner_role_code: str | None
    department_id: uuid.UUID | None
    department: DepartmentRef | None = None
    sla_hours: int
    requires_evidence: bool
    form_fields_json: list[dict[str, Any]]


class FmsFlowTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    category: FmsFlowCategory
    description: str | None
    branch_id: uuid.UUID | None
    branch: BranchRef | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    stages: list[FmsStageTemplateOut] = Field(default_factory=list)


class FmsFlowInstanceCreate(BaseModel):
    template_id: uuid.UUID
    title: str = Field(min_length=2, max_length=220)
    reference_code: str | None = Field(default=None, max_length=80)
    customer_or_vendor: str | None = Field(default=None, max_length=150)
    notes: str | None = Field(default=None, max_length=3000)
    priority: TaskPriority = TaskPriority.MEDIUM
    branch_id: uuid.UUID
    department_id: uuid.UUID | None = None
    stage_assignments: dict[int, uuid.UUID | None] = Field(default_factory=dict)

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        return v.strip()

    @field_validator("reference_code", "customer_or_vendor", "notes")
    @classmethod
    def clean_optional(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class FmsStageAssignPayload(BaseModel):
    assigned_employee_id: uuid.UUID | None = None


class FmsStageCompletePayload(BaseModel):
    action: Literal["complete", "skip"] = "complete"
    form_data: dict[str, Any] = Field(default_factory=dict)
    handoff_notes: str | None = Field(default=None, max_length=3000)

    @field_validator("handoff_notes")
    @classmethod
    def clean_notes(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class FmsFlowStatusUpdate(BaseModel):
    status: FmsFlowStatus
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class FmsStageAttachmentOut(BaseModel):
    """Public metadata for an FMS stage attachment (never exposes server paths)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    flow_instance_id: uuid.UUID
    stage_instance_id: uuid.UUID
    original_filename: str
    content_type: str
    file_size_bytes: int
    uploaded_by_user_id: uuid.UUID | None
    uploaded_by_user: ActorRef | None = None
    created_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def download_url(self) -> str:
        return f"/api/v1/fms/attachments/{self.id}/download"


class FmsStageInstanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    flow_instance_id: uuid.UUID
    stage_template_id: uuid.UUID | None
    step_order: int
    name: str
    description: str | None
    owner_role_code: str | None
    department_id: uuid.UUID | None
    department: DepartmentRef | None = None
    assigned_employee_id: uuid.UUID | None
    assigned_employee: EmployeeRef | None = None
    sla_hours: int
    due_at: datetime | None
    status: FmsStageStatus
    requires_evidence: bool
    form_schema_json: list[dict[str, Any]]
    form_data_json: dict[str, Any]
    handoff_notes: str | None
    started_at: datetime | None
    completed_at: datetime | None
    completed_by_user_id: uuid.UUID | None
    completed_by_user: ActorRef | None = None
    attachments: list[FmsStageAttachmentOut] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_overdue(self) -> bool:
        if self.due_at is None:
            return False
        if self.status not in (FmsStageStatus.PENDING.value, FmsStageStatus.IN_PROGRESS.value):
            return False
        due = (
            self.due_at
            if self.due_at.tzinfo is not None
            else self.due_at.replace(tzinfo=timezone.utc)
        )
        return datetime.now(timezone.utc) > due


class FmsFlowTemplateRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    category: FmsFlowCategory


class FmsFlowInstanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    flow_number: str
    template_id: uuid.UUID
    template: FmsFlowTemplateRef
    title: str
    reference_code: str | None
    customer_or_vendor: str | None
    notes: str | None
    priority: TaskPriority
    branch_id: uuid.UUID
    branch: BranchRef
    department_id: uuid.UUID | None
    department: DepartmentRef | None = None
    current_stage_order: int | None
    status: FmsFlowStatus
    started_at: datetime
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    stages: list[FmsStageInstanceOut] = Field(default_factory=list)
    attachments: list[FmsStageAttachmentOut] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_stages_count(self) -> int:
        return len(self.stages)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def completed_stages_count(self) -> int:
        return sum(
            1
            for s in self.stages
            if s.status in (FmsStageStatus.COMPLETED.value, FmsStageStatus.SKIPPED.value)
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def progress_percent(self) -> int:
        if not self.stages:
            return 0
        return round((self.completed_stages_count / len(self.stages)) * 100)
