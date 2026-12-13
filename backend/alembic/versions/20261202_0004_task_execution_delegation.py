"""Phase 4 task execution, delegation, submissions, and activity timeline

Revision ID: 0004_task_execution_delegation
Revises: 0003_tasks_and_checklists
Create Date: 2026-12-02 21:22:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_task_execution_delegation"
down_revision: Union[str, Sequence[str], None] = "0003_tasks_and_checklists"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add execution, delegation, and rejection fields to existing tasks table
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(
            sa.Column("progress_percent", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(
            sa.Column("is_delegated", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch_op.add_column(sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("submitted_by_user_id", sa.Uuid(as_uuid=True), nullable=True))
        batch_op.add_column(sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("rejected_by_user_id", sa.Uuid(as_uuid=True), nullable=True))
        batch_op.add_column(sa.Column("rejection_reason", sa.Text(), nullable=True))
        batch_op.create_check_constraint(
            "ck_tasks_progress_range",
            "progress_percent >= 0 AND progress_percent <= 100",
        )
        batch_op.create_foreign_key(
            op.f("fk_tasks_submitted_by_user_id_users"),
            "users",
            ["submitted_by_user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            op.f("fk_tasks_rejected_by_user_id_users"),
            "users",
            ["rejected_by_user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(op.f("ix_tasks_is_delegated"), ["is_delegated"], unique=False)

    # Enhance existing task_assignments table for delegation history
    with op.batch_alter_table("task_assignments") as batch_op:
        batch_op.add_column(sa.Column("previous_employee_id", sa.Uuid(as_uuid=True), nullable=True))
        batch_op.add_column(
            sa.Column(
                "assignment_type",
                sa.String(length=30),
                server_default="assigned",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("reason", sa.Text(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_task_assignments_previous_employee_id_employees"),
            "employees",
            ["previous_employee_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            op.f("ix_task_assignments_previous_employee_id"),
            ["previous_employee_id"],
            unique=False,
        )

    # Create task_progress_updates table
    op.create_table(
        "task_progress_updates",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("progress_percent", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "progress_percent >= 0 AND progress_percent <= 100",
            name="ck_task_progress_updates_range",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_task_progress_updates_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            name=op.f("fk_task_progress_updates_task_id_tasks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_progress_updates")),
    )
    op.create_index(
        op.f("ix_task_progress_updates_task_id"),
        "task_progress_updates",
        ["task_id"],
        unique=False,
    )

    # Create task_submissions table
    op.create_table(
        "task_submissions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("submission_number", sa.Integer(), nullable=False),
        sa.Column("submitted_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("submitted_by_employee_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("submission_notes", sa.Text(), nullable=True),
        sa.Column("review_status", sa.String(length=30), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_remarks", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"],
            ["users.id"],
            name=op.f("fk_task_submissions_reviewed_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by_employee_id"],
            ["employees.id"],
            name=op.f("fk_task_submissions_submitted_by_employee_id_employees"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by_user_id"],
            ["users.id"],
            name=op.f("fk_task_submissions_submitted_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            name=op.f("fk_task_submissions_task_id_tasks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_submissions")),
        sa.UniqueConstraint(
            "task_id",
            "submission_number",
            name="uq_task_submissions_task_number",
        ),
    )
    op.create_index(op.f("ix_task_submissions_task_id"), "task_submissions", ["task_id"], unique=False)

    # Create task_activity_logs table
    op.create_table(
        "task_activity_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("activity_type", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_task_activity_logs_actor_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            name=op.f("fk_task_activity_logs_task_id_tasks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_activity_logs")),
    )
    op.create_index(
        op.f("ix_task_activity_logs_activity_type"),
        "task_activity_logs",
        ["activity_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_task_activity_logs_actor_user_id"),
        "task_activity_logs",
        ["actor_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_task_activity_logs_created_at"),
        "task_activity_logs",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_task_activity_logs_task_id"),
        "task_activity_logs",
        ["task_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_task_activity_logs_task_id"), table_name="task_activity_logs")
    op.drop_index(op.f("ix_task_activity_logs_created_at"), table_name="task_activity_logs")
    op.drop_index(op.f("ix_task_activity_logs_actor_user_id"), table_name="task_activity_logs")
    op.drop_index(op.f("ix_task_activity_logs_activity_type"), table_name="task_activity_logs")
    op.drop_table("task_activity_logs")

    op.drop_index(op.f("ix_task_submissions_task_id"), table_name="task_submissions")
    op.drop_table("task_submissions")

    op.drop_index(op.f("ix_task_progress_updates_task_id"), table_name="task_progress_updates")
    op.drop_table("task_progress_updates")

    with op.batch_alter_table("task_assignments") as batch_op:
        batch_op.drop_index(op.f("ix_task_assignments_previous_employee_id"))
        batch_op.drop_constraint(
            op.f("fk_task_assignments_previous_employee_id_employees"),
            type_="foreignkey",
        )
        batch_op.drop_column("reason")
        batch_op.drop_column("assignment_type")
        batch_op.drop_column("previous_employee_id")

    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_index(op.f("ix_tasks_is_delegated"))
        batch_op.drop_constraint(op.f("fk_tasks_rejected_by_user_id_users"), type_="foreignkey")
        batch_op.drop_constraint(op.f("fk_tasks_submitted_by_user_id_users"), type_="foreignkey")
        batch_op.drop_constraint("ck_tasks_progress_range", type_="check")
        batch_op.drop_column("rejection_reason")
        batch_op.drop_column("rejected_by_user_id")
        batch_op.drop_column("rejected_at")
        batch_op.drop_column("submitted_by_user_id")
        batch_op.drop_column("started_at")
        batch_op.drop_column("is_delegated")
        batch_op.drop_column("progress_percent")
