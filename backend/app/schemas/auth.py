from __future__ import annotations

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class SubscriptionPlanRef(BaseModel):
    """Subscription plan summary embedded on organization responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    max_branches: int | None = None
    max_employees: int | None = None
    max_users: int | None = None


class OrganizationSummaryOut(BaseModel):
    """Lightweight tenant organization metadata exposed to authenticated users."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    subscription_status: str
    is_active: bool
    subscription_plan: SubscriptionPlanRef | None = None


class OrganizationProfileOut(BaseModel):
    """Full current organization profile & live workspace usage summary."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    owner_name: str
    business_email: str
    phone_number: str
    subscription_status: str
    is_active: bool
    created_at: datetime
    subscription_plan: SubscriptionPlanRef | None = None
    branch_count: int = 0
    employee_count: int = 0
    user_count: int = 0


class OrganizationUpdateRequest(BaseModel):
    """Editable organization profile details (Super Admin only)."""

    name: str | None = Field(default=None, min_length=2, max_length=160)
    owner_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone_number: str | None = Field(default=None, min_length=6, max_length=30)


class RoleOut(BaseModel):
    """Public role representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    hierarchy_level: int


class UserOut(BaseModel):
    """Authenticated user profile representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime
    role: RoleOut
    organization_id: uuid.UUID
    organization: OrganizationSummaryOut


class RegisterOrganizationRequest(BaseModel):
    """Public SaaS organization & owner registration payload."""

    organization_name: str = Field(min_length=2, max_length=160)
    owner_name: str = Field(min_length=2, max_length=150)
    business_email: EmailStr
    phone_number: str = Field(min_length=6, max_length=30)
    password: str = Field(min_length=8, max_length=256)
    confirm_password: str = Field(min_length=8, max_length=256)

    @field_validator("organization_name", "owner_name", "phone_number")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned

    @field_validator("business_email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @model_validator(mode="after")
    def validate_passwords_match(self) -> "RegisterOrganizationRequest":
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match.")
        if sum(ch.isdigit() for ch in self.phone_number) < 6:
            raise ValueError("Please enter a valid phone number.")
        return self


class LoginRequest(BaseModel):
    """Email and password login payload."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class RefreshTokenRequest(BaseModel):
    """Refresh token rotation / revocation payload."""

    refresh_token: str = Field(min_length=16, max_length=512)


class TokenResponse(BaseModel):
    """Access and refresh token bundle returned on login/refresh."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class ChangePasswordRequest(BaseModel):
    """Password change request for authenticated user."""

    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class MessageResponse(BaseModel):
    """Standard operation confirmation message."""

    message: str


class HealthResponse(BaseModel):
    """API and database health status."""

    status: str
    app_name: str
    environment: str
    database: str
    timestamp: datetime
