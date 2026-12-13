from __future__ import annotations

from datetime import datetime, time, timezone
from enum import Enum
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class NotificationCategory(str, Enum):
    TASKS = "tasks"
    CHECKLISTS = "checklists"
    VERIFICATION = "verification"
    FMS = "fms"
    ESCALATION = "escalation"
    SYSTEM = "system"


class NotificationType(str, Enum):
    TASK_ASSIGNED = "task_assigned"
    TASK_DELEGATED = "task_delegated"
    TASK_REASSIGNED = "task_reassigned"
    TASK_DUE_REMINDER = "task_due_reminder"
    TASK_OVERDUE = "task_overdue"
    TASK_SUBMITTED = "task_submitted"
    TASK_APPROVED = "task_approved"
    TASK_REJECTED = "task_rejected"
    TASK_RESUBMITTED = "task_resubmitted"
    CHECKLIST_ASSIGNED = "checklist_assigned"
    CHECKLIST_PENDING_REMINDER = "checklist_pending_reminder"
    CHECKLIST_MISSED = "checklist_missed"
    FMS_STAGE_ASSIGNED = "fms_stage_assigned"
    FMS_STAGE_DEADLINE = "fms_stage_deadline"
    FMS_STAGE_COMPLETED = "fms_stage_completed"
    FMS_STAGE_OVERDUE = "fms_stage_overdue"
    ESCALATION_ALERT = "escalation_alert"
    AUTOMATION_FAILURE = "automation_failure"


class AutomationJobKey(str, Enum):
    TASK_RECURRENCE_GENERATOR = "task_recurrence_generator"
    DAILY_CHECKLIST_GENERATOR = "daily_checklist_generator"
    DEADLINE_REMINDERS = "deadline_reminders"
    ESCALATION_EVALUATOR = "escalation_evaluator"


class EscalationTriggerType(str, Enum):
    OVERDUE_TASK = "overdue_task"
    PENDING_VERIFICATION = "pending_verification"
    OVERDUE_CHECKLIST = "overdue_checklist"
    OVERDUE_FMS_STAGE = "overdue_fms_stage"


DEFAULT_AUTOMATION_JOBS: list[dict[str, object]] = [
    {
        "job_key": AutomationJobKey.TASK_RECURRENCE_GENERATOR.value,
        "name": "Recurring Task Generator",
        "description": "Generates due daily, weekly, and monthly tasks from active recurrence rules without duplicates.",
        "is_enabled": True,
        "interval_minutes": 60,
        "run_at_time": time(8, 0),
        "timezone_name": "Asia/Kolkata",
        "config_json": {"lookahead_days": 0},
    },
    {
        "job_key": AutomationJobKey.DAILY_CHECKLIST_GENERATOR.value,
        "name": "Daily Checklist Generator",
        "description": "Generates daily checklist instances from active templates across branches and departments.",
        "is_enabled": True,
        "interval_minutes": 60,
        "run_at_time": time(8, 15),
        "timezone_name": "Asia/Kolkata",
        "config_json": {"lookahead_days": 0},
    },
    {
        "job_key": AutomationJobKey.DEADLINE_REMINDERS.value,
        "name": "Deadline & Overdue Reminders",
        "description": "Evaluates upcoming and overdue tasks, checklists, pending verifications, and FMS stages.",
        "is_enabled": True,
        "interval_minutes": 15,
        "run_at_time": None,
        "timezone_name": "Asia/Kolkata",
        "config_json": {
            "reminder_hours_before": [24, 2, 0],
            "remind_overdue": True,
            "pending_verification_hours": 12,
        },
    },
    {
        "job_key": AutomationJobKey.ESCALATION_EVALUATOR.value,
        "name": "Escalation Rule Evaluator",
        "description": "Checks active escalation rules and alerts designated managers when SLAs are breached.",
        "is_enabled": True,
        "interval_minutes": 30,
        "run_at_time": None,
        "timezone_name": "Asia/Kolkata",
        "config_json": {},
    },
]

DEFAULT_ESCALATION_RULES: list[dict[str, object]] = [
    {
        "code": "ESC-OVERDUE-TASK",
        "name": "Overdue Employee Task -> Branch Manager",
        "trigger_type": EscalationTriggerType.OVERDUE_TASK.value,
        "delay_hours": 4,
        "target_role_code": "branch_manager",
    },
    {
        "code": "ESC-PENDING-VERIF",
        "name": "Pending Verification SLA Breach -> Admin",
        "trigger_type": EscalationTriggerType.PENDING_VERIFICATION.value,
        "delay_hours": 24,
        "target_role_code": "admin",
    },
    {
        "code": "ESC-OVERDUE-CL",
        "name": "Missed Daily Checklist -> Branch Manager",
        "trigger_type": EscalationTriggerType.OVERDUE_CHECKLIST.value,
        "delay_hours": 2,
        "target_role_code": "branch_manager",
    },
    {
        "code": "ESC-OVERDUE-FMS",
        "name": "Overdue FMS Stage SLA -> Branch Manager",
        "trigger_type": EscalationTriggerType.OVERDUE_FMS_STAGE.value,
        "delay_hours": 4,
        "target_role_code": "branch_manager",
    },
]


class Notification(Base):
    """Per-user operational notification record."""

    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    recipient_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    notification_type: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), index=True, nullable=True)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_read: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )


class NotificationPreference(TimestampMixin, Base):
    """User preferences controlling optional notifications and email delivery."""

    __tablename__ = "notification_preferences"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_task_events: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_checklist_events: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_verification_events: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_fms_events: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_reminders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AutomationJob(TimestampMixin, Base):
    """Configured recurring background job definition and schedule."""

    __tablename__ = "automation_jobs"
    __table_args__ = (
        CheckConstraint("interval_minutes >= 1", name="ck_automation_jobs_interval_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    job_key: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    run_at_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    timezone_name: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    config_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    runs: Mapped[list["AutomationJobRun"]] = relationship(
        "AutomationJobRun",
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="AutomationJobRun.started_at.desc()",
    )


class AutomationJobRun(Base):
    """Immutable execution log entry for a scheduled or manual automation job run."""

    __tablename__ = "automation_job_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("automation_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_key: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    triggered_by: Mapped[str] = mapped_column(String(30), nullable=False, default="scheduler")
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(30), index=True, nullable=False, default="running")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    items_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notifications_sent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)

    job = relationship("AutomationJob", back_populates="runs")
    triggered_by_user = relationship("User", foreign_keys=[triggered_by_user_id], lazy="joined")


class ReminderDeliveryLog(Base):
    """Idempotency ledger preventing duplicate reminder notifications for the same deadline milestone."""

    __tablename__ = "reminder_delivery_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    event_key: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    recipient_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reminder_kind: Mapped[str] = mapped_column(String(50), nullable=False)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )


class EscalationRule(TimestampMixin, Base):
    """Configurable SLA breach escalation policy."""

    __tablename__ = "escalation_rules"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_escalation_rules_org_code"),
        CheckConstraint("delay_hours >= 0", name="ck_escalation_rules_delay_nonneg"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    delay_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    target_role_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("branches.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    target_user = relationship("User", foreign_keys=[target_user_id], lazy="joined")
    branch = relationship("Branch", lazy="joined")
    department = relationship("Department", lazy="joined")


class EscalationEvent(Base):
    """Recorded SLA breach escalation with deduplication key and resolution state."""

    __tablename__ = "escalation_events"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    rule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("escalation_rules.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    dedupe_key: Mapped[str] = mapped_column(String(220), unique=True, index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    notified_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(30), index=True, nullable=False, default="open")
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    escalated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    rule = relationship("EscalationRule", lazy="joined")
    notified_user = relationship("User", foreign_keys=[notified_user_id], lazy="joined")


class EmailDeliveryLog(Base):
    """Outbound SMTP delivery status log (never stores credentials)."""

    __tablename__ = "email_delivery_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    dedupe_key: Mapped[str | None] = mapped_column(String(220), unique=True, index=True, nullable=True)
    recipient_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    recipient_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    template_key: Mapped[str] = mapped_column(String(60), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

