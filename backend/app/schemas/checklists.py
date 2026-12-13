from __future__ import annotations

from datetime import date, datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.checklist import ChecklistInstanceStatus
from app.schemas.organization import BranchRef, DepartmentRef, EmployeeRef
from app.schemas.tasks import TaskSessionRef


def _clean_opt(v: str | None) -> str | None:
    if v is None:
        return None
    s = v.strip()
    return s or None


# --- Checklist Template Item Schemas ---


class ChecklistTemplateItemCreate(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    sort_order: int = Field(default=0, ge=0, le=1000)
    is_required: bool = True
    is_active: bool = True

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        return v.strip()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class ChecklistTemplateItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    sort_order: int | None = Field(default=None, ge=0, le=1000)
    is_required: bool | None = None
    is_active: bool | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class ChecklistTemplateItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    template_id: uuid.UUID
    title: str
    description: str | None
    sort_order: int
    is_required: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Checklist Template Schemas ---


class ChecklistTemplateCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    session_id: uuid.UUID | None = None
    is_active: bool = True
    items: list[ChecklistTemplateItemCreate] = Field(default_factory=list)

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str) -> str:
        return v.strip()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class ChecklistTemplateUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=40)
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    branch_id: uuid.UUID | None = None
    clear_branch: bool = False
    department_id: uuid.UUID | None = None
    clear_department: bool = False
    session_id: uuid.UUID | None = None
    clear_session: bool = False
    is_active: bool | None = None

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str | None) -> str | None:
        return v.strip().upper() if v is not None else None

    @field_validator("title")
    @classmethod
    def clean_title(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class ChecklistTemplateRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str
    is_active: bool


class ChecklistTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str
    description: str | None
    branch_id: uuid.UUID | None
    department_id: uuid.UUID | None
    session_id: uuid.UUID | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    branch: BranchRef | None = None
    department: DepartmentRef | None = None
    session: TaskSessionRef | None = None
    items: list[ChecklistTemplateItemOut] = Field(default_factory=list)


# --- Checklist Instance Schemas ---


class ChecklistGenerateRequest(BaseModel):
    template_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    scheduled_date: date
    assigned_employee_id: uuid.UUID | None = None


class ChecklistInstanceItemToggle(BaseModel):
    is_completed: bool
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, v: str | None) -> str | None:
        return _clean_opt(v)


class ChecklistInstanceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    instance_id: uuid.UUID
    template_item_id: uuid.UUID | None
    title: str
    description: str | None
    sort_order: int
    is_required: bool
    is_completed: bool
    completed_at: datetime | None
    completed_by_user_id: uuid.UUID | None
    notes: str | None


class ChecklistInstanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    template_id: uuid.UUID
    branch_id: uuid.UUID
    department_id: uuid.UUID | None
    session_id: uuid.UUID | None
    assigned_employee_id: uuid.UUID | None
    scheduled_date: date
    status: ChecklistInstanceStatus
    created_at: datetime
    updated_at: datetime
    template: ChecklistTemplateRef
    branch: BranchRef
    department: DepartmentRef | None = None
    session: TaskSessionRef | None = None
    assigned_employee: EmployeeRef | None = None
    items: list[ChecklistInstanceItemOut] = Field(default_factory=list)
    total_items: int = 0
    completed_items: int = 0
    progress_percent: int = 0
