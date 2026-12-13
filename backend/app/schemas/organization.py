from __future__ import annotations

from datetime import date, datetime
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.role import RoleCode
from app.schemas.auth import RoleOut


def _normalize_code(value: str) -> str:
    return value.strip().upper()


def _normalize_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


class BranchRef(BaseModel):
    """Lightweight branch reference embedded in related entities."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    is_active: bool


class DepartmentRef(BaseModel):
    """Lightweight department reference embedded in related entities."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    is_active: bool


class DesignationRef(BaseModel):
    """Lightweight designation reference embedded in related entities."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    is_active: bool


class EmployeeRef(BaseModel):
    """Lightweight employee reference embedded in user or manager views."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_code: str
    full_name: str
    is_active: bool


class UserRef(BaseModel):
    """Lightweight login account summary embedded in employee details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    is_active: bool
    role: RoleOut


# --- Branch Schemas ---


class BranchBase(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=150)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=1000)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        return _normalize_code(v)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()

    @field_validator("city", "state", "address", "phone")
    @classmethod
    def clean_optional(cls, v: str | None) -> str | None:
        return _normalize_optional_text(v)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: EmailStr | None) -> str | None:
        return str(v).strip().lower() if v is not None else None


class BranchCreate(BranchBase):
    pass


class BranchUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=150)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=1000)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    is_active: bool | None = None

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str | None) -> str | None:
        return _normalize_code(v) if v is not None else None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None

    @field_validator("city", "state", "address", "phone")
    @classmethod
    def clean_optional(cls, v: str | None) -> str | None:
        return _normalize_optional_text(v)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: EmailStr | None) -> str | None:
        return str(v).strip().lower() if v is not None else None


class BranchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    city: str | None
    state: str | None
    address: str | None
    phone: str | None
    email: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Department Schemas ---


class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        return _normalize_code(v)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _normalize_optional_text(v)


class DepartmentUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str | None) -> str | None:
        return _normalize_code(v) if v is not None else None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _normalize_optional_text(v)


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Designation Schemas ---


class DesignationCreate(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    department_id: uuid.UUID | None = None
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        return _normalize_code(v)

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _normalize_optional_text(v)


class DesignationUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    department_id: uuid.UUID | None = None
    is_active: bool | None = None

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str | None) -> str | None:
        return _normalize_code(v) if v is not None else None

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None

    @field_validator("description")
    @classmethod
    def clean_desc(cls, v: str | None) -> str | None:
        return _normalize_optional_text(v)


class DesignationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None
    department_id: uuid.UUID | None
    department: DepartmentRef | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Employee Schemas ---


class EmployeeCreate(BaseModel):
    employee_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    branch_id: uuid.UUID
    department_id: uuid.UUID
    designation_id: uuid.UUID
    reporting_manager_id: uuid.UUID | None = None
    date_of_joining: date | None = None
    is_active: bool = True

    @field_validator("employee_code")
    @classmethod
    def clean_emp_code(cls, v: str) -> str:
        return _normalize_code(v)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, v: str | None) -> str | None:
        return _normalize_optional_text(v)


class EmployeeUpdate(BaseModel):
    employee_code: str | None = Field(default=None, min_length=2, max_length=40)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    designation_id: uuid.UUID | None = None
    reporting_manager_id: uuid.UUID | None = None
    date_of_joining: date | None = None
    is_active: bool | None = None

    @field_validator("employee_code")
    @classmethod
    def clean_emp_code(cls, v: str | None) -> str | None:
        return _normalize_code(v) if v is not None else None

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: EmailStr | None) -> str | None:
        return str(v).strip().lower() if v is not None else None

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, v: str | None) -> str | None:
        return _normalize_optional_text(v)


class EmployeeCreateAccountRequest(BaseModel):
    password: str = Field(min_length=8, max_length=256)
    role_code: RoleCode = RoleCode.EMPLOYEE
    branch_ids: list[uuid.UUID] = Field(default_factory=list)


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_code: str
    full_name: str
    email: str
    phone: str | None
    branch_id: uuid.UUID
    department_id: uuid.UUID
    designation_id: uuid.UUID
    reporting_manager_id: uuid.UUID | None
    user_id: uuid.UUID | None
    date_of_joining: date | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    branch: BranchRef
    department: DepartmentRef
    designation: DesignationRef
    reporting_manager: EmployeeRef | None = None
    user: UserRef | None = None


# --- User & Role Management Schemas ---


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=256)
    role_code: RoleCode = RoleCode.EMPLOYEE
    is_active: bool = True
    employee_id: uuid.UUID | None = None
    branch_ids: list[uuid.UUID] = Field(default_factory=list)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    role_code: RoleCode | None = None
    is_active: bool | None = None
    employee_id: uuid.UUID | None = None
    unlink_employee: bool = False
    branch_ids: list[uuid.UUID] | None = None

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None


class UserResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=256)


class UserManageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime
    role: RoleOut
    employee: EmployeeRef | None = None
    assigned_branches: list[BranchRef] = Field(default_factory=list)
