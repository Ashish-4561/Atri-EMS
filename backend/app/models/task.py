from __future__ import annotations

from datetime import date, datetime, time, timezone
from enum import StrEnum
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TaskStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUBMITTED_FOR_VERIFICATION = "submitted_for_verification"
    APPROVED = "approved"
    REJECTED = "rejected"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"


class RecurrenceFrequency(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class AssignmentType(StrEnum):
    ASSIGNED = "assigned"
    DELEGATED = "delegated"
    REASSIGNED = "reassigned"


class SubmissionReviewStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class TaskActivityType(StrEnum):
    TASK_CREATED = "task_created"
    TASK_ASSIGNED = "task_assigned"
    TASK_DELEGATED = "task_delegated"
    TASK_REASSIGNED = "task_reassigned"
    TASK_STARTED = "task_started"
    PROGRESS_UPDATED = "progress_updated"
    NOTE_ADDED = "note_added"
    TASK_SUBMITTED = "task_submitted"
    TASK_RESUBMITTED = "task_resubmitted"
    TASK_APPROVED = "task_approved"
    TASK_REJECTED = "task_rejected"
    TASK_ARCHIVED = "task_archived"
    TASK_RESTORED = "task_restored"
    STATUS_CHANGED = "status_changed"


class TaskRecurrenceRule(TimestampMixin, Base):
    """Recurring task template and schedule rule that generates duplicate-safe Task instances."""

    __tablename__ = "task_recurrence_rules"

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
    title: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("branches.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    assigned_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("employees.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("task_sessions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default=TaskPriority.MEDIUM.value)
    frequency: Mapped[str] = mapped_column(String(20), nullable=False)
    interval_value: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    days_of_week: Mapped[str | None] = mapped_column(String(50), nullable=True)
    day_of_month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    due_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    branch = relationship("Branch", lazy="joined")
    department = relationship("Department", lazy="joined")
    assigned_employee = relationship("Employee", lazy="joined")
    session = relationship("TaskSession", lazy="joined")


class Task(TimestampMixin, Base):
    """Operational task instance (one-time or generated from a recurrence rule)."""

    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "task_code",
            name="uq_tasks_org_code",
        ),
        UniqueConstraint(
            "recurrence_rule_id",
            "occurrence_date",
            name="uq_tasks_recurrence_occurrence",
        ),
        CheckConstraint(
            "progress_percent >= 0 AND progress_percent <= 100",
            name="ck_tasks_progress_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    task_code: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    branch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("branches.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("departments.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    assigned_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("employees.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("task_sessions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    recurrence_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("task_recurrence_rules.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    occurrence_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    priority: Mapped[str] = mapped_column(
        String(20),
        index=True,
        nullable=False,
        default=TaskPriority.MEDIUM.value,
    )
    status: Mapped[str] = mapped_column(
        String(40),
        index=True,
        nullable=False,
        default=TaskStatus.PENDING.value,
    )
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_delegated: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False, default=False)

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    due_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False, default=False)

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    completion_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    branch = relationship("Branch", lazy="joined")
    department = relationship("Department", lazy="joined")
    assigned_employee = relationship("Employee", lazy="joined")
    session = relationship("TaskSession", lazy="joined")
    recurrence_rule = relationship("TaskRecurrenceRule", lazy="joined")
    assignments: Mapped[list["TaskAssignment"]] = relationship(
        "TaskAssignment",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskAssignment.assigned_at.desc()",
    )
    progress_updates: Mapped[list["TaskProgressUpdate"]] = relationship(
        "TaskProgressUpdate",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskProgressUpdate.created_at.desc()",
    )
    submissions: Mapped[list["TaskSubmission"]] = relationship(
        "TaskSubmission",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskSubmission.submission_number.desc()",
    )
    activity_logs: Mapped[list["TaskActivityLog"]] = relationship(
        "TaskActivityLog",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskActivityLog.created_at.desc()",
    )
    attachments: Mapped[list["TaskSubmissionAttachment"]] = relationship(
        "TaskSubmissionAttachment",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskSubmissionAttachment.created_at.desc()",
    )


class TaskAssignment(Base):
    """Tracks historical, delegated, and current employee assignments for each task."""

    __tablename__ = "task_assignments"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("employees.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    previous_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("employees.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    assigned_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assignment_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=AssignmentType.ASSIGNED.value,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    task: Mapped["Task"] = relationship("Task", back_populates="assignments")
    employee = relationship("Employee", foreign_keys=[employee_id], lazy="joined")
    previous_employee = relationship("Employee", foreign_keys=[previous_employee_id], lazy="joined")
    assigned_by_user = relationship("User", foreign_keys=[assigned_by_user_id], lazy="joined")


class TaskProgressUpdate(Base):
    """Stores execution progress percentage updates and field notes submitted on a task."""

    __tablename__ = "task_progress_updates"
    __table_args__ = (
        CheckConstraint(
            "progress_percent >= 0 AND progress_percent <= 100",
            name="ck_task_progress_updates_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    task: Mapped["Task"] = relationship("Task", back_populates="progress_updates")
    created_by_user = relationship("User", foreign_keys=[created_by_user_id], lazy="joined")


class TaskSubmission(Base):
    """Records every completion submission, verification review, and rejection remark."""

    __tablename__ = "task_submissions"
    __table_args__ = (
        UniqueConstraint(
            "task_id",
            "submission_number",
            name="uq_task_submissions_task_number",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    submission_number: Mapped[int] = mapped_column(Integer, nullable=False)
    submitted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    submitted_by_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("employees.id", ondelete="SET NULL"),
        nullable=True,
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    submission_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=SubmissionReviewStatus.PENDING_REVIEW.value,
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    task: Mapped["Task"] = relationship("Task", back_populates="submissions")
    submitted_by_user = relationship("User", foreign_keys=[submitted_by_user_id], lazy="joined")
    submitted_by_employee = relationship(
        "Employee", foreign_keys=[submitted_by_employee_id], lazy="joined"
    )
    reviewed_by_user = relationship("User", foreign_keys=[reviewed_by_user_id], lazy="joined")
    attachments: Mapped[list["TaskSubmissionAttachment"]] = relationship(
        "TaskSubmissionAttachment",
        back_populates="submission",
        order_by="TaskSubmissionAttachment.created_at.desc()",
    )


class TaskActivityLog(Base):
    """Immutable database-backed timeline of all task lifecycle, delegation, and execution events."""

    __tablename__ = "task_activity_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    activity_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    task: Mapped["Task"] = relationship("Task", back_populates="activity_logs")
    actor_user = relationship("User", foreign_keys=[actor_user_id], lazy="joined")
