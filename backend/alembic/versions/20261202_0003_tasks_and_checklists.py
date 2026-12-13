"""Phase 3 task management, sessions, recurrence rules, and daily checklists

Revision ID: 0003_tasks_and_checklists
Revises: 0002_organization_structure
Create Date: 2026-12-02 21:05:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_tasks_and_checklists"
down_revision: Union[str, Sequence[str], None] = "0002_organization_structure"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "task_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_sessions")),
    )
    op.create_index(op.f("ix_task_sessions_code"), "task_sessions", ["code"], unique=True)

    op.create_table(
        "task_recurrence_rules",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("branch_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("department_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("assigned_employee_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("frequency", sa.String(length=20), nullable=False),
        sa.Column("interval_value", sa.Integer(), nullable=False),
        sa.Column("days_of_week", sa.String(length=50), nullable=True),
        sa.Column("day_of_month", sa.Integer(), nullable=True),
        sa.Column("due_time", sa.Time(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assigned_employee_id"],
            ["employees.id"],
            name=op.f("fk_task_recurrence_rules_assigned_employee_id_employees"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_task_recurrence_rules_branch_id_branches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_task_recurrence_rules_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name=op.f("fk_task_recurrence_rules_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["task_sessions.id"],
            name=op.f("fk_task_recurrence_rules_session_id_task_sessions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_recurrence_rules")),
    )
    op.create_index(
        op.f("ix_task_recurrence_rules_assigned_employee_id"),
        "task_recurrence_rules",
        ["assigned_employee_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_task_recurrence_rules_branch_id"),
        "task_recurrence_rules",
        ["branch_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_task_recurrence_rules_department_id"),
        "task_recurrence_rules",
        ["department_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_task_recurrence_rules_session_id"),
        "task_recurrence_rules",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_task_recurrence_rules_title"),
        "task_recurrence_rules",
        ["title"],
        unique=False,
    )

    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("task_code", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("branch_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("department_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("assigned_employee_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("recurrence_rule_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("occurrence_date", sa.Date(), nullable=True),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("due_time", sa.Time(), nullable=True),
        sa.Column("is_archived", sa.Boolean(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("completion_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assigned_employee_id"],
            ["employees.id"],
            name=op.f("fk_tasks_assigned_employee_id_employees"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_tasks_branch_id_branches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_tasks_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name=op.f("fk_tasks_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["recurrence_rule_id"],
            ["task_recurrence_rules.id"],
            name=op.f("fk_tasks_recurrence_rule_id_task_recurrence_rules"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["task_sessions.id"],
            name=op.f("fk_tasks_session_id_task_sessions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name=op.f("fk_tasks_verified_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tasks")),
        sa.UniqueConstraint(
            "recurrence_rule_id",
            "occurrence_date",
            name="uq_tasks_recurrence_occurrence",
        ),
    )
    op.create_index(op.f("ix_tasks_assigned_employee_id"), "tasks", ["assigned_employee_id"], unique=False)
    op.create_index(op.f("ix_tasks_branch_id"), "tasks", ["branch_id"], unique=False)
    op.create_index(op.f("ix_tasks_department_id"), "tasks", ["department_id"], unique=False)
    op.create_index(op.f("ix_tasks_due_date"), "tasks", ["due_date"], unique=False)
    op.create_index(op.f("ix_tasks_is_archived"), "tasks", ["is_archived"], unique=False)
    op.create_index(op.f("ix_tasks_priority"), "tasks", ["priority"], unique=False)
    op.create_index(op.f("ix_tasks_recurrence_rule_id"), "tasks", ["recurrence_rule_id"], unique=False)
    op.create_index(op.f("ix_tasks_session_id"), "tasks", ["session_id"], unique=False)
    op.create_index(op.f("ix_tasks_status"), "tasks", ["status"], unique=False)
    op.create_index(op.f("ix_tasks_task_code"), "tasks", ["task_code"], unique=True)
    op.create_index(op.f("ix_tasks_title"), "tasks", ["title"], unique=False)

    op.create_table(
        "task_assignments",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("task_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("employee_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("assigned_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["assigned_by_user_id"],
            ["users.id"],
            name=op.f("fk_task_assignments_assigned_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["employee_id"],
            ["employees.id"],
            name=op.f("fk_task_assignments_employee_id_employees"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            name=op.f("fk_task_assignments_task_id_tasks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_assignments")),
    )
    op.create_index(op.f("ix_task_assignments_employee_id"), "task_assignments", ["employee_id"], unique=False)
    op.create_index(op.f("ix_task_assignments_task_id"), "task_assignments", ["task_id"], unique=False)

    op.create_table(
        "checklist_templates",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("branch_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("department_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_checklist_templates_branch_id_branches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_checklist_templates_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name=op.f("fk_checklist_templates_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["task_sessions.id"],
            name=op.f("fk_checklist_templates_session_id_task_sessions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checklist_templates")),
    )
    op.create_index(op.f("ix_checklist_templates_branch_id"), "checklist_templates", ["branch_id"], unique=False)
    op.create_index(op.f("ix_checklist_templates_code"), "checklist_templates", ["code"], unique=True)
    op.create_index(
        op.f("ix_checklist_templates_department_id"),
        "checklist_templates",
        ["department_id"],
        unique=False,
    )
    op.create_index(op.f("ix_checklist_templates_session_id"), "checklist_templates", ["session_id"], unique=False)
    op.create_index(op.f("ix_checklist_templates_title"), "checklist_templates", ["title"], unique=False)

    op.create_table(
        "checklist_template_items",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("template_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_required", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["checklist_templates.id"],
            name=op.f("fk_checklist_template_items_template_id_checklist_templates"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checklist_template_items")),
    )
    op.create_index(
        op.f("ix_checklist_template_items_template_id"),
        "checklist_template_items",
        ["template_id"],
        unique=False,
    )

    op.create_table(
        "checklist_instances",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("template_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("branch_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("department_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("session_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("assigned_employee_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("generated_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assigned_employee_id"],
            ["employees.id"],
            name=op.f("fk_checklist_instances_assigned_employee_id_employees"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_checklist_instances_branch_id_branches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["departments.id"],
            name=op.f("fk_checklist_instances_department_id_departments"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["generated_by_user_id"],
            ["users.id"],
            name=op.f("fk_checklist_instances_generated_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["task_sessions.id"],
            name=op.f("fk_checklist_instances_session_id_task_sessions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["checklist_templates.id"],
            name=op.f("fk_checklist_instances_template_id_checklist_templates"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checklist_instances")),
        sa.UniqueConstraint(
            "template_id",
            "branch_id",
            "scheduled_date",
            name="uq_checklist_instances_template_branch_date",
        ),
    )
    op.create_index(
        op.f("ix_checklist_instances_assigned_employee_id"),
        "checklist_instances",
        ["assigned_employee_id"],
        unique=False,
    )
    op.create_index(op.f("ix_checklist_instances_branch_id"), "checklist_instances", ["branch_id"], unique=False)
    op.create_index(
        op.f("ix_checklist_instances_department_id"),
        "checklist_instances",
        ["department_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_checklist_instances_scheduled_date"),
        "checklist_instances",
        ["scheduled_date"],
        unique=False,
    )
    op.create_index(op.f("ix_checklist_instances_session_id"), "checklist_instances", ["session_id"], unique=False)
    op.create_index(op.f("ix_checklist_instances_status"), "checklist_instances", ["status"], unique=False)
    op.create_index(op.f("ix_checklist_instances_template_id"), "checklist_instances", ["template_id"], unique=False)

    op.create_table(
        "checklist_instance_items",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("instance_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("template_item_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_required", sa.Boolean(), nullable=False),
        sa.Column("is_completed", sa.Boolean(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["completed_by_user_id"],
            ["users.id"],
            name=op.f("fk_checklist_instance_items_completed_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["instance_id"],
            ["checklist_instances.id"],
            name=op.f("fk_checklist_instance_items_instance_id_checklist_instances"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["template_item_id"],
            ["checklist_template_items.id"],
            name=op.f("fk_checklist_instance_items_template_item_id_checklist_template_items"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checklist_instance_items")),
    )
    op.create_index(
        op.f("ix_checklist_instance_items_instance_id"),
        "checklist_instance_items",
        ["instance_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_checklist_instance_items_instance_id"), table_name="checklist_instance_items")
    op.drop_table("checklist_instance_items")

    op.drop_index(op.f("ix_checklist_instances_template_id"), table_name="checklist_instances")
    op.drop_index(op.f("ix_checklist_instances_status"), table_name="checklist_instances")
    op.drop_index(op.f("ix_checklist_instances_session_id"), table_name="checklist_instances")
    op.drop_index(op.f("ix_checklist_instances_scheduled_date"), table_name="checklist_instances")
    op.drop_index(op.f("ix_checklist_instances_department_id"), table_name="checklist_instances")
    op.drop_index(op.f("ix_checklist_instances_branch_id"), table_name="checklist_instances")
    op.drop_index(op.f("ix_checklist_instances_assigned_employee_id"), table_name="checklist_instances")
    op.drop_table("checklist_instances")

    op.drop_index(op.f("ix_checklist_template_items_template_id"), table_name="checklist_template_items")
    op.drop_table("checklist_template_items")

    op.drop_index(op.f("ix_checklist_templates_title"), table_name="checklist_templates")
    op.drop_index(op.f("ix_checklist_templates_session_id"), table_name="checklist_templates")
    op.drop_index(op.f("ix_checklist_templates_department_id"), table_name="checklist_templates")
    op.drop_index(op.f("ix_checklist_templates_code"), table_name="checklist_templates")
    op.drop_index(op.f("ix_checklist_templates_branch_id"), table_name="checklist_templates")
    op.drop_table("checklist_templates")

    op.drop_index(op.f("ix_task_assignments_task_id"), table_name="task_assignments")
    op.drop_index(op.f("ix_task_assignments_employee_id"), table_name="task_assignments")
    op.drop_table("task_assignments")

    op.drop_index(op.f("ix_tasks_title"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_task_code"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_status"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_session_id"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_recurrence_rule_id"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_priority"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_is_archived"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_due_date"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_department_id"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_branch_id"), table_name="tasks")
    op.drop_index(op.f("ix_tasks_assigned_employee_id"), table_name="tasks")
    op.drop_table("tasks")

    op.drop_index(op.f("ix_task_recurrence_rules_title"), table_name="task_recurrence_rules")
    op.drop_index(op.f("ix_task_recurrence_rules_session_id"), table_name="task_recurrence_rules")
    op.drop_index(op.f("ix_task_recurrence_rules_department_id"), table_name="task_recurrence_rules")
    op.drop_index(op.f("ix_task_recurrence_rules_branch_id"), table_name="task_recurrence_rules")
    op.drop_index(op.f("ix_task_recurrence_rules_assigned_employee_id"), table_name="task_recurrence_rules")
    op.drop_table("task_recurrence_rules")

    op.drop_index(op.f("ix_task_sessions_code"), table_name="task_sessions")
    op.drop_table("task_sessions")
