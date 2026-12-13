from __future__ import annotations

from datetime import datetime, time
from typing import Any, Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.automation import (
    EscalationTriggerType,
    NotificationCategory,
    NotificationType,
)
from app.models.role import RoleCode
from app.schemas.organization import BranchRef, DepartmentRef
from app.schemas.tasks import ActorRef


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient_user_id: uuid.UUID
    notification_type: str
    category: str
    title: str
    message: str
    entity_type: str | None
    entity_id: uuid.UUID | None
    is_mandatory: bool
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class NotificationUnreadCountOut(BaseModel):
    unread_count: int


class NotificationPreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    email_enabled: bool
    in_app_enabled: bool
    notify_task_events: bool
    notify_checklist_events: bool
    notify_verification_events: bool
    notify_fms_events: bool
    notify_reminders: bool
    updated_at: datetime


class NotificationPreferenceUpdate(BaseModel):
    email_enabled: bool | None = None
    in_app_enabled: bool | None = None
    notify_task_events: bool | None = None
    notify_checklist_events: bool | None = None
    notify_verification_events: bool | None = None
    notify_fms_events: bool | None = None
    notify_reminders: bool | None = None


class AutomationJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_key: str
    name: str
    description: str | None
    is_enabled: bool
    interval_minutes: int
    run_at_time: time | None
    timezone_name: str
    config_json: dict[str, Any]
    last_run_at: datetime | None
    next_run_at: datetime | None
    last_status: str | None
    last_error: str | None
    updated_at: datetime


class AutomationJobUpdate(BaseModel):
    is_enabled: bool | None = None
    interval_minutes: int | None = Field(default=None, ge=1, le=10080)
    run_at_time: time | None = None
    clear_run_at_time: bool = False
    timezone_name: str | None = Field(default=None, min_length=2, max_length=64)
    config_json: dict[str, Any] | None = None


class AutomationJobRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_id: uuid.UUID
    job_key: str
    triggered_by: str
    triggered_by_user_id: uuid.UUID | None
    triggered_by_user: ActorRef | None = None
    status: str
    started_at: datetime
    finished_at: datetime | None
    items_processed: int
    notifications_sent: int
    summary_message: str | None
    error_detail: str | None


class EscalationRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    trigger_type: EscalationTriggerType
    delay_hours: int
    target_role_code: str | None
    target_user_id: uuid.UUID | None
    target_user: ActorRef | None = None
    branch_id: uuid.UUID | None
    branch: BranchRef | None = None
    department_id: uuid.UUID | None
    department: DepartmentRef | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class EscalationRuleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=160)
    trigger_type: EscalationTriggerType
    delay_hours: int = Field(default=4, ge=0, le=720)
    target_role_code: RoleCode | None = None
    target_user_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def clean_code(cls, v: str) -> str:
        return v.strip().upper().replace(" ", "-")

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class EscalationRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    delay_hours: int | None = Field(default=None, ge=0, le=720)
    target_role_code: RoleCode | None = None
    target_user_id: uuid.UUID | None = None
    clear_target_user: bool = False
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    is_active: bool | None = None


class EscalationRuleRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    trigger_type: str


class EscalationEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rule_id: uuid.UUID
    rule: EscalationRuleRef | None = None
    entity_type: str
    entity_id: uuid.UUID
    notified_user_id: uuid.UUID | None
    notified_user: ActorRef | None = None
    status: str
    summary: str
    escalated_at: datetime
    resolved_at: datetime | None


class EscalationEventStatusUpdate(BaseModel):
    status: Literal["acknowledged", "resolved"]


class EmailDeliveryLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient_email: str
    recipient_user_id: uuid.UUID | None
    template_key: str
    subject: str
    status: str
    error_message: str | None
    sent_at: datetime | None
    created_at: datetime


class SmtpStatusOut(BaseModel):
    configured: bool
    smtp_host: str | None = None
    smtp_port: int | None = None
    from_email: str | None = None
    business_timezone: str
    scheduler_enabled: bool

