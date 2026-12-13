"""Phase 7 automation, notifications, escalations, and email logs

Revision ID: 0007_automation_notifications
Revises: 0006_fms_management
Create Date: 2026-12-02 22:35:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_automation_notifications"
down_revision: Union[str, None] = "0006_fms_management"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "recipient_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("notification_type", sa.String(length=60), nullable=False),
        sa.Column("category", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=True),
        sa.Column("entity_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_notifications_recipient_user_id", "notifications", ["recipient_user_id"])
    op.create_index("ix_notifications_notification_type", "notifications", ["notification_type"])
    op.create_index("ix_notifications_category", "notifications", ["category"])
    op.create_index("ix_notifications_entity_id", "notifications", ["entity_id"])
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"])
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"])

    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("email_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("in_app_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_task_events", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_checklist_events", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_verification_events", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_fms_events", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_reminders", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_notification_preferences_user_id",
        "notification_preferences",
        ["user_id"],
        unique=True,
    )

    op.create_table(
        "automation_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("job_key", sa.String(length=60), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("interval_minutes", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("run_at_time", sa.Time(), nullable=True),
        sa.Column("timezone_name", sa.String(length=64), nullable=False, server_default="Asia/Kolkata"),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_status", sa.String(length=30), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("interval_minutes >= 1", name="ck_automation_jobs_interval_pos"),
    )
    op.create_index("ix_automation_jobs_job_key", "automation_jobs", ["job_key"], unique=True)

    op.create_table(
        "automation_job_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "job_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("automation_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("job_key", sa.String(length=60), nullable=False),
        sa.Column("triggered_by", sa.String(length=30), nullable=False, server_default="scheduler"),
        sa.Column(
            "triggered_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="running"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("items_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notifications_sent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary_message", sa.Text(), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
    )
    op.create_index("ix_automation_job_runs_job_id", "automation_job_runs", ["job_id"])
    op.create_index("ix_automation_job_runs_job_key", "automation_job_runs", ["job_key"])
    op.create_index("ix_automation_job_runs_status", "automation_job_runs", ["status"])
    op.create_index("ix_automation_job_runs_started_at", "automation_job_runs", ["started_at"])

    op.create_table(
        "reminder_delivery_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("event_key", sa.String(length=200), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "recipient_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("reminder_kind", sa.String(length=50), nullable=False),
        sa.Column(
            "sent_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_reminder_delivery_logs_event_key",
        "reminder_delivery_logs",
        ["event_key"],
        unique=True,
    )
    op.create_index("ix_reminder_delivery_logs_entity_type", "reminder_delivery_logs", ["entity_type"])
    op.create_index("ix_reminder_delivery_logs_entity_id", "reminder_delivery_logs", ["entity_id"])
    op.create_index(
        "ix_reminder_delivery_logs_recipient_user_id",
        "reminder_delivery_logs",
        ["recipient_user_id"],
    )

    op.create_table(
        "escalation_rules",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("trigger_type", sa.String(length=50), nullable=False),
        sa.Column("delay_hours", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("target_role_code", sa.String(length=50), nullable=True),
        sa.Column(
            "target_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "branch_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("branches.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "department_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("departments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("delay_hours >= 0", name="ck_escalation_rules_delay_nonneg"),
    )
    op.create_index("ix_escalation_rules_code", "escalation_rules", ["code"], unique=True)
    op.create_index("ix_escalation_rules_trigger_type", "escalation_rules", ["trigger_type"])
    op.create_index("ix_escalation_rules_branch_id", "escalation_rules", ["branch_id"])
    op.create_index("ix_escalation_rules_department_id", "escalation_rules", ["department_id"])

    op.create_table(
        "escalation_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "rule_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("escalation_rules.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dedupe_key", sa.String(length=220), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "notified_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="open"),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column(
            "escalated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_escalation_events_rule_id", "escalation_events", ["rule_id"])
    op.create_index("ix_escalation_events_dedupe_key", "escalation_events", ["dedupe_key"], unique=True)
    op.create_index("ix_escalation_events_entity_type", "escalation_events", ["entity_type"])
    op.create_index("ix_escalation_events_entity_id", "escalation_events", ["entity_id"])
    op.create_index("ix_escalation_events_notified_user_id", "escalation_events", ["notified_user_id"])
    op.create_index("ix_escalation_events_status", "escalation_events", ["status"])
    op.create_index("ix_escalation_events_escalated_at", "escalation_events", ["escalated_at"])

    op.create_table(
        "email_delivery_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("dedupe_key", sa.String(length=220), nullable=True),
        sa.Column("recipient_email", sa.String(length=255), nullable=False),
        sa.Column(
            "recipient_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("template_key", sa.String(length=60), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_email_delivery_logs_dedupe_key", "email_delivery_logs", ["dedupe_key"], unique=True)
    op.create_index("ix_email_delivery_logs_recipient_email", "email_delivery_logs", ["recipient_email"])
    op.create_index("ix_email_delivery_logs_recipient_user_id", "email_delivery_logs", ["recipient_user_id"])
    op.create_index("ix_email_delivery_logs_status", "email_delivery_logs", ["status"])
    op.create_index("ix_email_delivery_logs_created_at", "email_delivery_logs", ["created_at"])


def downgrade() -> None:
    for idx, tbl in (
        ("ix_email_delivery_logs_created_at", "email_delivery_logs"),
        ("ix_email_delivery_logs_status", "email_delivery_logs"),
        ("ix_email_delivery_logs_recipient_user_id", "email_delivery_logs"),
        ("ix_email_delivery_logs_recipient_email", "email_delivery_logs"),
        ("ix_email_delivery_logs_dedupe_key", "email_delivery_logs"),
    ):
        op.drop_index(idx, table_name=tbl)
    op.drop_table("email_delivery_logs")

    for idx in (
        "ix_escalation_events_escalated_at",
        "ix_escalation_events_status",
        "ix_escalation_events_notified_user_id",
        "ix_escalation_events_entity_id",
        "ix_escalation_events_entity_type",
        "ix_escalation_events_dedupe_key",
        "ix_escalation_events_rule_id",
    ):
        op.drop_index(idx, table_name="escalation_events")
    op.drop_table("escalation_events")

    for idx in (
        "ix_escalation_rules_department_id",
        "ix_escalation_rules_branch_id",
        "ix_escalation_rules_trigger_type",
        "ix_escalation_rules_code",
    ):
        op.drop_index(idx, table_name="escalation_rules")
    op.drop_table("escalation_rules")

    for idx in (
        "ix_reminder_delivery_logs_recipient_user_id",
        "ix_reminder_delivery_logs_entity_id",
        "ix_reminder_delivery_logs_entity_type",
        "ix_reminder_delivery_logs_event_key",
    ):
        op.drop_index(idx, table_name="reminder_delivery_logs")
    op.drop_table("reminder_delivery_logs")

    for idx in (
        "ix_automation_job_runs_started_at",
        "ix_automation_job_runs_status",
        "ix_automation_job_runs_job_key",
        "ix_automation_job_runs_job_id",
    ):
        op.drop_index(idx, table_name="automation_job_runs")
    op.drop_table("automation_job_runs")

    op.drop_index("ix_automation_jobs_job_key", table_name="automation_jobs")
    op.drop_table("automation_jobs")

    op.drop_index("ix_notification_preferences_user_id", table_name="notification_preferences")
    op.drop_table("notification_preferences")

    for idx in (
        "ix_notifications_created_at",
        "ix_notifications_is_read",
        "ix_notifications_entity_id",
        "ix_notifications_category",
        "ix_notifications_notification_type",
        "ix_notifications_recipient_user_id",
    ):
        op.drop_index(idx, table_name="notifications")
    op.drop_table("notifications")

