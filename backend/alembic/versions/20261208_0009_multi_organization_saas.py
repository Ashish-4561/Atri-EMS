"""Phase 9 Multi-Organization SaaS & Atri EMS foundation

Revision ID: 0009_multi_organization_saas
Revises: 0008_ai_assistant
Create Date: 2026-12-08 11:45:00.000000
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa

revision: str = "0009_multi_organization_saas"
down_revision: Union[str, None] = "0008_ai_assistant"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TENANT_TABLES_REQUIRED = (
    "users",
    "branches",
    "departments",
    "designations",
    "employees",
    "task_sessions",
    "task_recurrence_rules",
    "tasks",
    "checklist_templates",
    "checklist_instances",
    "fms_flow_templates",
    "fms_flow_instances",
    "notifications",
    "escalation_rules",
    "escalation_events",
    "ai_conversations",
)

TENANT_TABLES_OPTIONAL = (
    "audit_logs",
    "email_delivery_logs",
)

ALL_TENANT_TABLES = TENANT_TABLES_REQUIRED + TENANT_TABLES_OPTIONAL


def upgrade() -> None:
    bind = op.get_bind()
    now = datetime.now(timezone.utc)

    # 1. Create subscription_plans and organizations tables
    op.create_table(
        "subscription_plans",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("max_branches", sa.Integer(), nullable=True),
        sa.Column("max_employees", sa.Integer(), nullable=True),
        sa.Column("max_users", sa.Integer(), nullable=True),
        sa.Column("features_json", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_subscription_plans_code", "subscription_plans", ["code"], unique=True)

    op.create_table(
        "organizations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("owner_name", sa.String(length=150), nullable=False),
        sa.Column("business_email", sa.String(length=255), nullable=False),
        sa.Column("phone_number", sa.String(length=30), nullable=False),
        sa.Column(
            "subscription_plan_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "subscription_status",
            sa.String(length=30),
            nullable=False,
            server_default="active",
        ),
        sa.Column("trial_ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("subscription_starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("subscription_ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("max_branches_override", sa.Integer(), nullable=True),
        sa.Column("max_employees_override", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_organizations_name", "organizations", ["name"])
    op.create_index("ix_organizations_slug", "organizations", ["slug"], unique=True)
    op.create_index("ix_organizations_business_email", "organizations", ["business_email"])
    op.create_index(
        "ix_organizations_subscription_plan_id", "organizations", ["subscription_plan_id"]
    )
    op.create_index(
        "ix_organizations_subscription_status", "organizations", ["subscription_status"]
    )

    plans_tbl = sa.table(
        "subscription_plans",
        sa.column("id", sa.Uuid(as_uuid=True)),
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("max_branches", sa.Integer),
        sa.column("max_employees", sa.Integer),
        sa.column("max_users", sa.Integer),
        sa.column("features_json", sa.JSON),
        sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )

    full_features = {
        "tasks": True,
        "checklists": True,
        "fms": True,
        "reports": True,
        "automation": True,
        "ai_assistant": True,
    }
    enterprise_plan_id = uuid.uuid4()
    op.bulk_insert(
        plans_tbl,
        [
            {
                "id": uuid.uuid4(),
                "code": "standard",
                "name": "Standard SaaS",
                "description": "Default unrestricted workspace plan for Atri EMS organizations.",
                "max_branches": None,
                "max_employees": None,
                "max_users": None,
                "features_json": full_features,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": uuid.uuid4(),
                "code": "starter",
                "name": "Starter",
                "description": "Subscription-ready starter tier placeholder (future billing integration).",
                "max_branches": 3,
                "max_employees": 50,
                "max_users": 50,
                "features_json": full_features,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": uuid.uuid4(),
                "code": "growth",
                "name": "Growth",
                "description": "Subscription-ready multi-branch growth tier placeholder.",
                "max_branches": 15,
                "max_employees": 250,
                "max_users": 250,
                "features_json": full_features,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            },
            {
                "id": enterprise_plan_id,
                "code": "enterprise",
                "name": "Enterprise",
                "description": "Subscription-ready enterprise tier with custom capacity.",
                "max_branches": None,
                "max_employees": None,
                "max_users": None,
                "features_json": full_features,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            },
        ],
    )

    # 2. Add nullable organization_id to every tenant table before backfill
    for table_name in ALL_TENANT_TABLES:
        op.add_column(
            table_name,
            sa.Column("organization_id", sa.Uuid(as_uuid=True), nullable=True),
        )

    # 3. Preserve existing legacy data by attaching every existing row to the legacy Dhanraj organization
    has_existing_rows = False
    for probe_table in ALL_TENANT_TABLES:
        cnt = bind.execute(sa.text(f"SELECT COUNT(*) FROM {probe_table}")).scalar()
        if cnt and int(cnt) > 0:
            has_existing_rows = True
            break

    if has_existing_rows:
        owner_row = bind.execute(
            sa.text(
                "SELECT u.full_name, u.email FROM users u "
                "LEFT JOIN roles r ON u.role_id = r.id "
                "ORDER BY CASE WHEN r.code = 'super_admin' THEN 0 ELSE 1 END, u.created_at ASC "
                "LIMIT 1"
            )
        ).first()
        owner_name = str(owner_row[0]) if owner_row and owner_row[0] else "Super Admin"
        business_email = (
            str(owner_row[1]) if owner_row and owner_row[1] else "admin@dhanrajjewellers.com"
        )

        legacy_org_id = uuid.uuid4()
        orgs_tbl = sa.table(
            "organizations",
            sa.column("id", sa.Uuid(as_uuid=True)),
            sa.column("name", sa.String),
            sa.column("slug", sa.String),
            sa.column("owner_name", sa.String),
            sa.column("business_email", sa.String),
            sa.column("phone_number", sa.String),
            sa.column("subscription_plan_id", sa.Uuid(as_uuid=True)),
            sa.column("subscription_status", sa.String),
            sa.column("is_active", sa.Boolean),
            sa.column("created_at", sa.DateTime(timezone=True)),
            sa.column("updated_at", sa.DateTime(timezone=True)),
        )
        op.bulk_insert(
            orgs_tbl,
            [
                {
                    "id": legacy_org_id,
                    "name": "Dhanraj Jain Jewellers",
                    "slug": "dhanraj-jain-jewellers",
                    "owner_name": owner_name,
                    "business_email": business_email,
                    "phone_number": "N/A",
                    "subscription_plan_id": enterprise_plan_id,
                    "subscription_status": "active",
                    "is_active": True,
                    "created_at": now,
                    "updated_at": now,
                }
            ],
        )

        for table_name in ALL_TENANT_TABLES:
            bind.execute(
                sa.text(f"UPDATE {table_name} SET organization_id = :org_id WHERE organization_id IS NULL"),
                {"org_id": legacy_org_id},
            )

    # 4. Enforce NOT NULL / FKs, create organization_id indexes, and replace global unique indexes
    #    with tenant-scoped composite unique constraints.
    composite_uniques: dict[str, tuple[str | None, list[tuple[str, str, list[str]]]]] = {
        "branches": (
            "ix_branches_code",
            [("uq_branches_org_code", "branches", ["organization_id", "code"])],
        ),
        "departments": (
            "ix_departments_code",
            [("uq_departments_org_code", "departments", ["organization_id", "code"])],
        ),
        "designations": (
            "ix_designations_code",
            [("uq_designations_org_code", "designations", ["organization_id", "code"])],
        ),
        "employees": (
            None,
            [
                ("uq_employees_org_code", "employees", ["organization_id", "employee_code"]),
                ("uq_employees_org_email", "employees", ["organization_id", "email"]),
            ],
        ),
        "task_sessions": (
            "ix_task_sessions_code",
            [("uq_task_sessions_org_code", "task_sessions", ["organization_id", "code"])],
        ),
        "tasks": (
            "ix_tasks_task_code",
            [("uq_tasks_org_code", "tasks", ["organization_id", "task_code"])],
        ),
        "checklist_templates": (
            "ix_checklist_templates_code",
            [("uq_checklist_templates_org_code", "checklist_templates", ["organization_id", "code"])],
        ),
        "fms_flow_templates": (
            "ix_fms_flow_templates_code",
            [("uq_fms_templates_org_code", "fms_flow_templates", ["organization_id", "code"])],
        ),
        "fms_flow_instances": (
            "ix_fms_flow_instances_flow_number",
            [("uq_fms_flows_org_number", "fms_flow_instances", ["organization_id", "flow_number"])],
        ),
        "escalation_rules": (
            "ix_escalation_rules_code",
            [("uq_escalation_rules_org_code", "escalation_rules", ["organization_id", "code"])],
        ),
    }

    # Drop legacy global unique indexes before batch alters
    op.drop_index("ix_branches_code", table_name="branches")
    op.create_index("ix_branches_code", "branches", ["code"])

    op.drop_index("ix_departments_code", table_name="departments")
    op.create_index("ix_departments_code", "departments", ["code"])

    op.drop_index("ix_designations_code", table_name="designations")
    op.create_index("ix_designations_code", "designations", ["code"])

    op.drop_index("ix_employees_employee_code", table_name="employees")
    op.create_index("ix_employees_employee_code", "employees", ["employee_code"])
    op.drop_index("ix_employees_email", table_name="employees")
    op.create_index("ix_employees_email", "employees", ["email"])

    op.drop_index("ix_task_sessions_code", table_name="task_sessions")
    op.create_index("ix_task_sessions_code", "task_sessions", ["code"])

    op.drop_index("ix_tasks_task_code", table_name="tasks")
    op.create_index("ix_tasks_task_code", "tasks", ["task_code"])

    op.drop_index("ix_checklist_templates_code", table_name="checklist_templates")
    op.create_index("ix_checklist_templates_code", "checklist_templates", ["code"])

    op.drop_index("ix_fms_flow_templates_code", table_name="fms_flow_templates")
    op.create_index("ix_fms_flow_templates_code", "fms_flow_templates", ["code"])

    op.drop_index("ix_fms_flow_instances_flow_number", table_name="fms_flow_instances")
    op.create_index("ix_fms_flow_instances_flow_number", "fms_flow_instances", ["flow_number"])

    op.drop_index("ix_escalation_rules_code", table_name="escalation_rules")
    op.create_index("ix_escalation_rules_code", "escalation_rules", ["code"])

    cascade_delete_orgs = {
        "task_sessions",
        "task_recurrence_rules",
        "notifications",
        "escalation_rules",
        "escalation_events",
        "email_delivery_logs",
        "ai_conversations",
    }

    for table_name in ALL_TENANT_TABLES:
        is_optional = table_name in TENANT_TABLES_OPTIONAL
        ondelete_mode = (
            "SET NULL"
            if table_name == "audit_logs"
            else ("CASCADE" if table_name in cascade_delete_orgs else "RESTRICT")
        )
        with op.batch_alter_table(table_name) as batch_op:
            if not is_optional:
                batch_op.alter_column(
                    "organization_id",
                    existing_type=sa.Uuid(as_uuid=True),
                    nullable=False,
                )
            batch_op.create_foreign_key(
                f"fk_{table_name}_organization_id_organizations",
                "organizations",
                ["organization_id"],
                ["id"],
                ondelete=ondelete_mode,
            )
            batch_op.create_index(f"ix_{table_name}_organization_id", ["organization_id"])
            if table_name in composite_uniques:
                _, uq_specs = composite_uniques[table_name]
                for uq_name, _, uq_cols in uq_specs:
                    batch_op.create_unique_constraint(uq_name, uq_cols)


def downgrade() -> None:
    composite_uniques = {
        "branches": ["uq_branches_org_code"],
        "departments": ["uq_departments_org_code"],
        "designations": ["uq_designations_org_code"],
        "employees": ["uq_employees_org_code", "uq_employees_org_email"],
        "task_sessions": ["uq_task_sessions_org_code"],
        "tasks": ["uq_tasks_org_code"],
        "checklist_templates": ["uq_checklist_templates_org_code"],
        "fms_flow_templates": ["uq_fms_templates_org_code"],
        "fms_flow_instances": ["uq_fms_flows_org_number"],
        "escalation_rules": ["uq_escalation_rules_org_code"],
    }

    for table_name in reversed(ALL_TENANT_TABLES):
        with op.batch_alter_table(table_name) as batch_op:
            for uq_name in composite_uniques.get(table_name, []):
                batch_op.drop_constraint(uq_name, type_="unique")
            batch_op.drop_index(f"ix_{table_name}_organization_id")
            batch_op.drop_constraint(
                f"fk_{table_name}_organization_id_organizations",
                type_="foreignkey",
            )
            batch_op.drop_column("organization_id")

    # Restore original single-column unique indexes
    for tbl, idx_name, cols in (
        ("escalation_rules", "ix_escalation_rules_code", ["code"]),
        ("fms_flow_instances", "ix_fms_flow_instances_flow_number", ["flow_number"]),
        ("fms_flow_templates", "ix_fms_flow_templates_code", ["code"]),
        ("checklist_templates", "ix_checklist_templates_code", ["code"]),
        ("tasks", "ix_tasks_task_code", ["task_code"]),
        ("task_sessions", "ix_task_sessions_code", ["code"]),
        ("employees", "ix_employees_email", ["email"]),
        ("employees", "ix_employees_employee_code", ["employee_code"]),
        ("designations", "ix_designations_code", ["code"]),
        ("departments", "ix_departments_code", ["code"]),
        ("branches", "ix_branches_code", ["code"]),
    ):
        op.drop_index(idx_name, table_name=tbl)
        op.create_index(idx_name, tbl, cols, unique=True)

    op.drop_index("ix_organizations_subscription_status", table_name="organizations")
    op.drop_index("ix_organizations_subscription_plan_id", table_name="organizations")
    op.drop_index("ix_organizations_business_email", table_name="organizations")
    op.drop_index("ix_organizations_slug", table_name="organizations")
    op.drop_index("ix_organizations_name", table_name="organizations")
    op.drop_table("organizations")

    op.drop_index("ix_subscription_plans_code", table_name="subscription_plans")
    op.drop_table("subscription_plans")
