"""Phase 5 FMS management and stage forms tables

Revision ID: 0006_fms_management
Revises: 0005_verification_evidence_audit
Create Date: 2026-12-02 22:10:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_fms_management"
down_revision: Union[str, None] = "0005_verification_evidence_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fms_flow_templates",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False, server_default="general"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "branch_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("branches.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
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
    op.create_index("ix_fms_flow_templates_code", "fms_flow_templates", ["code"], unique=True)
    op.create_index("ix_fms_flow_templates_name", "fms_flow_templates", ["name"])
    op.create_index("ix_fms_flow_templates_category", "fms_flow_templates", ["category"])
    op.create_index("ix_fms_flow_templates_branch_id", "fms_flow_templates", ["branch_id"])

    op.create_table(
        "fms_stage_templates",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "template_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("fms_flow_templates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_role_code", sa.String(length=50), nullable=True),
        sa.Column(
            "department_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("departments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("sla_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("requires_evidence", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("form_fields_json", sa.JSON(), nullable=False),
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
        sa.UniqueConstraint("template_id", "step_order", name="uq_fms_stage_template_order"),
        sa.CheckConstraint("step_order >= 1", name="ck_fms_stage_tmpl_step_pos"),
        sa.CheckConstraint("sla_hours >= 1", name="ck_fms_stage_tmpl_sla_pos"),
    )
    op.create_index(
        "ix_fms_stage_templates_template_id", "fms_stage_templates", ["template_id"]
    )

    op.create_table(
        "fms_flow_instances",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("flow_number", sa.String(length=40), nullable=False),
        sa.Column(
            "template_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("fms_flow_templates.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("reference_code", sa.String(length=80), nullable=True),
        sa.Column("customer_or_vendor", sa.String(length=150), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("priority", sa.String(length=20), nullable=False, server_default="medium"),
        sa.Column(
            "branch_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("branches.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "department_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("departments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("current_stage_order", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="in_progress"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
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
    op.create_index("ix_fms_flow_instances_flow_number", "fms_flow_instances", ["flow_number"], unique=True)
    op.create_index("ix_fms_flow_instances_template_id", "fms_flow_instances", ["template_id"])
    op.create_index("ix_fms_flow_instances_title", "fms_flow_instances", ["title"])
    op.create_index("ix_fms_flow_instances_reference_code", "fms_flow_instances", ["reference_code"])
    op.create_index("ix_fms_flow_instances_branch_id", "fms_flow_instances", ["branch_id"])
    op.create_index("ix_fms_flow_instances_department_id", "fms_flow_instances", ["department_id"])
    op.create_index("ix_fms_flow_instances_status", "fms_flow_instances", ["status"])

    op.create_table(
        "fms_stage_instances",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "flow_instance_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("fms_flow_instances.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "stage_template_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("fms_stage_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_role_code", sa.String(length=50), nullable=True),
        sa.Column(
            "department_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("departments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_employee_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("sla_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="pending"),
        sa.Column("requires_evidence", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("form_schema_json", sa.JSON(), nullable=False),
        sa.Column("form_data_json", sa.JSON(), nullable=False),
        sa.Column("handoff_notes", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "completed_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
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
        sa.UniqueConstraint("flow_instance_id", "step_order", name="uq_fms_stage_instance_order"),
        sa.CheckConstraint("step_order >= 1", name="ck_fms_stage_inst_step_pos"),
        sa.CheckConstraint("sla_hours >= 1", name="ck_fms_stage_inst_sla_pos"),
    )
    op.create_index(
        "ix_fms_stage_instances_flow_instance_id", "fms_stage_instances", ["flow_instance_id"]
    )
    op.create_index(
        "ix_fms_stage_instances_assigned_employee_id",
        "fms_stage_instances",
        ["assigned_employee_id"],
    )
    op.create_index("ix_fms_stage_instances_status", "fms_stage_instances", ["status"])

    op.create_table(
        "fms_stage_attachments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "flow_instance_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("fms_flow_instances.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "stage_instance_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("fms_stage_instances.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_backend", sa.String(length=30), nullable=False, server_default="local"),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column(
            "uploaded_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("file_size_bytes > 0", name="ck_fms_att_file_size_pos"),
    )
    op.create_index(
        "ix_fms_stage_attachments_flow_instance_id",
        "fms_stage_attachments",
        ["flow_instance_id"],
    )
    op.create_index(
        "ix_fms_stage_attachments_stage_instance_id",
        "fms_stage_attachments",
        ["stage_instance_id"],
    )
    op.create_index(
        "ix_fms_stage_attachments_stored_filename",
        "fms_stage_attachments",
        ["stored_filename"],
        unique=True,
    )
    op.create_index(
        "ix_fms_stage_attachments_uploaded_by_user_id",
        "fms_stage_attachments",
        ["uploaded_by_user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_fms_stage_attachments_uploaded_by_user_id", table_name="fms_stage_attachments")
    op.drop_index("ix_fms_stage_attachments_stored_filename", table_name="fms_stage_attachments")
    op.drop_index("ix_fms_stage_attachments_stage_instance_id", table_name="fms_stage_attachments")
    op.drop_index("ix_fms_stage_attachments_flow_instance_id", table_name="fms_stage_attachments")
    op.drop_table("fms_stage_attachments")

    op.drop_index("ix_fms_stage_instances_status", table_name="fms_stage_instances")
    op.drop_index("ix_fms_stage_instances_assigned_employee_id", table_name="fms_stage_instances")
    op.drop_index("ix_fms_stage_instances_flow_instance_id", table_name="fms_stage_instances")
    op.drop_table("fms_stage_instances")

    op.drop_index("ix_fms_flow_instances_status", table_name="fms_flow_instances")
    op.drop_index("ix_fms_flow_instances_department_id", table_name="fms_flow_instances")
    op.drop_index("ix_fms_flow_instances_branch_id", table_name="fms_flow_instances")
    op.drop_index("ix_fms_flow_instances_reference_code", table_name="fms_flow_instances")
    op.drop_index("ix_fms_flow_instances_title", table_name="fms_flow_instances")
    op.drop_index("ix_fms_flow_instances_template_id", table_name="fms_flow_instances")
    op.drop_index("ix_fms_flow_instances_flow_number", table_name="fms_flow_instances")
    op.drop_table("fms_flow_instances")

    op.drop_index("ix_fms_stage_templates_template_id", table_name="fms_stage_templates")
    op.drop_table("fms_stage_templates")

    op.drop_index("ix_fms_flow_templates_branch_id", table_name="fms_flow_templates")
    op.drop_index("ix_fms_flow_templates_category", table_name="fms_flow_templates")
    op.drop_index("ix_fms_flow_templates_name", table_name="fms_flow_templates")
    op.drop_index("ix_fms_flow_templates_code", table_name="fms_flow_templates")
    op.drop_table("fms_flow_templates")
