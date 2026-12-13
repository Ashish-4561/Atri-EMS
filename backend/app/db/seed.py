from __future__ import annotations

import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.automation import (
    AutomationJob,
    DEFAULT_AUTOMATION_JOBS,
    DEFAULT_ESCALATION_RULES,
    EscalationRule,
)
from app.models.fms import DEFAULT_FMS_TEMPLATES, FmsFlowTemplate, FmsStageTemplate
from app.models.organization_saas import (
    DEFAULT_SUBSCRIPTION_PLANS,
    Organization,
    SubscriptionPlan,
    SubscriptionStatus,
)
from app.models.role import ROLE_DEFINITIONS, Role, RoleCode
from app.models.task_session import DEFAULT_TASK_SESSIONS, TaskSession
from app.models.user import User


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug[:80] or "organization"


def generate_unique_org_slug(db: Session, name: str) -> str:
    base = _slugify(name)
    candidate = base
    suffix = 2
    while db.scalar(select(Organization).where(Organization.slug == candidate)) is not None:
        candidate = f"{base[:72]}-{suffix}"
        suffix += 1
    return candidate


def seed_roles(db: Session) -> dict[str, Role]:
    """Ensure all canonical system roles exist and return them keyed by code."""
    roles_by_code: dict[str, Role] = {}
    for definition in ROLE_DEFINITIONS:
        code = str(definition["code"])
        role = db.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(
                code=code,
                name=str(definition["name"]),
                description=str(definition["description"]),
                hierarchy_level=int(definition["hierarchy_level"]),  # type: ignore[arg-type]
            )
            db.add(role)
        else:
            role.name = str(definition["name"])
            role.description = str(definition["description"])
            role.hierarchy_level = int(definition["hierarchy_level"])  # type: ignore[arg-type]
        roles_by_code[code] = role
    db.commit()
    for role in roles_by_code.values():
        db.refresh(role)
    return roles_by_code


def seed_subscription_plans(db: Session) -> dict[str, SubscriptionPlan]:
    """Seed canonical future-ready SaaS subscription plan tiers idempotently."""
    plans_by_code: dict[str, SubscriptionPlan] = {}
    for definition in DEFAULT_SUBSCRIPTION_PLANS:
        code = str(definition["code"])
        plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == code))
        if plan is None:
            plan = SubscriptionPlan(
                code=code,
                name=str(definition["name"]),
                description=str(definition.get("description") or ""),
                max_branches=definition.get("max_branches"),  # type: ignore[arg-type]
                max_employees=definition.get("max_employees"),  # type: ignore[arg-type]
                max_users=definition.get("max_users"),  # type: ignore[arg-type]
                features_json=dict(definition.get("features_json") or {}),  # type: ignore[arg-type]
                is_active=bool(definition.get("is_active", True)),
            )
            db.add(plan)
        plans_by_code[code] = plan
    db.commit()
    for plan in plans_by_code.values():
        db.refresh(plan)
    return plans_by_code


def seed_default_sessions(
    db: Session, organization_id: uuid.UUID
) -> dict[str, TaskSession]:
    """Seed initial configurable task sessions for an organization if none exist yet."""
    existing = list(
        db.scalars(select(TaskSession).where(TaskSession.organization_id == organization_id)).all()
    )
    sessions_by_code: dict[str, TaskSession] = {}
    if existing:
        for session_obj in existing:
            sessions_by_code[session_obj.code] = session_obj
        return sessions_by_code

    for definition in DEFAULT_TASK_SESSIONS:
        code = str(definition["code"])
        session_obj = TaskSession(
            organization_id=organization_id,
            code=code,
            name=str(definition["name"]),
            start_time=definition["start_time"],  # type: ignore[arg-type]
            end_time=definition["end_time"],  # type: ignore[arg-type]
            display_order=int(definition["display_order"]),  # type: ignore[arg-type]
            is_active=True,
        )
        db.add(session_obj)
        sessions_by_code[code] = session_obj
    db.commit()
    for session_obj in sessions_by_code.values():
        db.refresh(session_obj)
    return sessions_by_code


def seed_default_fms_templates(
    db: Session, organization_id: uuid.UUID
) -> dict[str, FmsFlowTemplate]:
    """Seed starter FMS flow templates idempotently within an organization."""
    templates_by_code: dict[str, FmsFlowTemplate] = {}
    for definition in DEFAULT_FMS_TEMPLATES:
        code = str(definition["code"])
        existing = db.scalar(
            select(FmsFlowTemplate).where(
                FmsFlowTemplate.organization_id == organization_id,
                FmsFlowTemplate.code == code,
            )
        )
        if existing is None:
            tmpl = FmsFlowTemplate(
                organization_id=organization_id,
                code=code,
                name=str(definition["name"]),
                category=str(definition["category"]),
                description=str(definition.get("description") or ""),
                is_active=True,
            )
            db.add(tmpl)
            db.flush()
            for stage_def in definition["stages"]:  # type: ignore[attr-defined]
                db.add(
                    FmsStageTemplate(
                        template_id=tmpl.id,
                        step_order=int(stage_def["step_order"]),
                        name=str(stage_def["name"]),
                        description=str(stage_def.get("description") or ""),
                        owner_role_code=stage_def.get("owner_role_code"),
                        sla_hours=int(stage_def.get("sla_hours", 24)),
                        requires_evidence=bool(stage_def.get("requires_evidence", False)),
                        form_fields_json=list(stage_def.get("form_fields_json") or []),
                    )
                )
            templates_by_code[code] = tmpl
        else:
            templates_by_code[code] = existing
    db.commit()
    for tmpl in templates_by_code.values():
        db.refresh(tmpl)
    return templates_by_code


def seed_default_automation(
    db: Session, organization_id: uuid.UUID | None = None
) -> None:
    """Seed platform automation jobs and organization escalation rules idempotently."""
    for jdef in DEFAULT_AUTOMATION_JOBS:
        key = str(jdef["job_key"])
        existing = db.scalar(select(AutomationJob).where(AutomationJob.job_key == key))
        if existing is None:
            db.add(
                AutomationJob(
                    job_key=key,
                    name=str(jdef["name"]),
                    description=str(jdef.get("description") or ""),
                    is_enabled=bool(jdef.get("is_enabled", True)),
                    interval_minutes=int(jdef.get("interval_minutes", 15)),  # type: ignore[arg-type]
                    run_at_time=jdef.get("run_at_time"),  # type: ignore[arg-type]
                    timezone_name=str(jdef.get("timezone_name", "Asia/Kolkata")),
                    config_json=dict(jdef.get("config_json") or {}),  # type: ignore[arg-type]
                    last_status="idle",
                )
            )
    if organization_id is not None:
        for rdef in DEFAULT_ESCALATION_RULES:
            code = str(rdef["code"])
            existing_r = db.scalar(
                select(EscalationRule).where(
                    EscalationRule.organization_id == organization_id,
                    EscalationRule.code == code,
                )
            )
            if existing_r is None:
                db.add(
                    EscalationRule(
                        organization_id=organization_id,
                        code=code,
                        name=str(rdef["name"]),
                        trigger_type=str(rdef["trigger_type"]),
                        delay_hours=int(rdef.get("delay_hours", 4)),  # type: ignore[arg-type]
                        target_role_code=str(rdef["target_role_code"]),
                        is_active=True,
                    )
                )
    db.commit()


def seed_organization_defaults(
    db: Session, organization_id: uuid.UUID, *, include_fms_blueprints: bool = False
) -> None:
    """Provision starter operational configuration (sessions & escalation rules) for a new tenant."""
    seed_default_sessions(db, organization_id)
    seed_default_automation(db, organization_id)
    if include_fms_blueprints:
        seed_default_fms_templates(db, organization_id)


def seed_super_admin(db: Session, settings: Settings) -> User:
    """Create initial organization and Super Admin user if not already present."""
    seed_roles(db)
    plans = seed_subscription_plans(db)
    email = settings.seed_super_admin_email.strip().lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        return existing

    # Reuse first existing organization if bootstrapping an admin inside an existing tenant, else create one
    org = db.scalar(select(Organization).order_by(Organization.created_at.asc()).limit(1))
    if org is None:
        org = Organization(
            name=settings.seed_org_name.strip(),
            slug=generate_unique_org_slug(db, settings.seed_org_name),
            owner_name=settings.seed_super_admin_name.strip(),
            business_email=email,
            phone_number="+91 0000000000",
            subscription_plan_id=plans["standard"].id,
            subscription_status=SubscriptionStatus.ACTIVE.value,
            is_active=True,
        )
        db.add(org)
        db.flush()
        seed_organization_defaults(db, org.id, include_fms_blueprints=True)

    super_admin_role = db.scalar(select(Role).where(Role.code == RoleCode.SUPER_ADMIN.value))
    assert super_admin_role is not None
    user = User(
        email=email,
        full_name=settings.seed_super_admin_name.strip(),
        password_hash=hash_password(settings.seed_super_admin_password),
        role_id=super_admin_role.id,
        organization_id=org.id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def run_seed() -> None:
    """CLI entrypoint to seed roles, subscription plans, platform automation jobs, and initial organization."""
    settings = get_settings()
    with SessionLocal() as db:
        seed_roles(db)
        seed_subscription_plans(db)
        seed_default_automation(db)
        user = seed_super_admin(db, settings)
        seed_organization_defaults(db, user.organization_id, include_fms_blueprints=True)
        print(
            f"Seeded Atri EMS roles, plans, organization ({user.organization.name}), "
            f"and Super Admin account: {user.email}"
        )


if __name__ == "__main__":
    run_seed()
