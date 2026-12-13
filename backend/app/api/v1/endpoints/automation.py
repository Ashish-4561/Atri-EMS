from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.automation import EmailDeliveryLog
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.automation import (
    AutomationJobOut,
    AutomationJobRunOut,
    AutomationJobUpdate,
    EmailDeliveryLogOut,
    EscalationEventOut,
    EscalationEventStatusUpdate,
    EscalationRuleCreate,
    EscalationRuleOut,
    EscalationRuleUpdate,
    SmtpStatusOut,
)
from app.schemas.common import PaginatedResponse
from app.services import automation_service, email_service
from app.services.pagination import paginate_select

router = APIRouter(prefix="/automation", tags=["Automation & Escalations"])

_ADMIN_ROLES = (RoleCode.SUPER_ADMIN, RoleCode.ADMIN)
_ESCALATION_VIEW_ROLES = (
    RoleCode.SUPER_ADMIN,
    RoleCode.ADMIN,
    RoleCode.BRANCH_MANAGER,
    RoleCode.DEPARTMENT_MANAGER,
)


# --- Jobs & Execution History ---


@router.get("/jobs", response_model=list[AutomationJobOut])
def list_jobs(
    _: User = Depends(require_roles(*_ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> list[AutomationJobOut]:
    return [AutomationJobOut.model_validate(j) for j in automation_service.list_jobs(db)]


@router.patch("/jobs/{job_key}", response_model=AutomationJobOut)
def update_job(
    job_key: str,
    payload: AutomationJobUpdate,
    current_user: User = Depends(require_roles(*_ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> AutomationJobOut:
    job = automation_service.update_job(db, current_user, job_key, payload)
    return AutomationJobOut.model_validate(job)


@router.post("/jobs/{job_key}/run", response_model=AutomationJobRunOut)
def trigger_job_run(
    job_key: str,
    current_user: User = Depends(require_roles(*_ADMIN_ROLES)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AutomationJobRunOut:
    run = automation_service.run_automation_job(
        db,
        job_key,
        triggered_by="manual",
        actor=current_user,
        settings=settings,
    )
    return AutomationJobRunOut.model_validate(run)


@router.get("/runs", response_model=PaginatedResponse[AutomationJobRunOut])
def list_job_runs(
    job_key: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_roles(*_ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AutomationJobRunOut]:
    items, total, total_pages = automation_service.list_job_runs(
        db, job_key=job_key, status=status_filter, page=page, page_size=page_size
    )
    return PaginatedResponse(
        items=[AutomationJobRunOut.model_validate(r) for r in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


# --- Escalation Rules & Events ---


@router.get("/escalation-rules", response_model=list[EscalationRuleOut])
def list_escalation_rules(
    current_user: User = Depends(require_roles(*_ESCALATION_VIEW_ROLES)),
    db: Session = Depends(get_db),
) -> list[EscalationRuleOut]:
    return [
        EscalationRuleOut.model_validate(r)
        for r in automation_service.list_escalation_rules(db, current_user)
    ]


@router.post(
    "/escalation-rules",
    response_model=EscalationRuleOut,
    status_code=status.HTTP_201_CREATED,
)
def create_escalation_rule(
    payload: EscalationRuleCreate,
    current_user: User = Depends(require_roles(*_ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> EscalationRuleOut:
    rule = automation_service.create_escalation_rule(db, current_user, payload)
    return EscalationRuleOut.model_validate(rule)


@router.patch("/escalation-rules/{rule_id}", response_model=EscalationRuleOut)
def update_escalation_rule(
    rule_id: uuid.UUID,
    payload: EscalationRuleUpdate,
    current_user: User = Depends(require_roles(*_ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> EscalationRuleOut:
    rule = automation_service.update_escalation_rule(db, current_user, rule_id, payload)
    return EscalationRuleOut.model_validate(rule)


@router.get("/escalations", response_model=PaginatedResponse[EscalationEventOut])
def list_escalation_events(
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles(*_ESCALATION_VIEW_ROLES)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[EscalationEventOut]:
    items, total, total_pages = automation_service.list_escalation_events(
        db, current_user, status=status_filter, page=page, page_size=page_size
    )
    return PaginatedResponse(
        items=[EscalationEventOut.model_validate(e) for e in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.patch("/escalations/{event_id}", response_model=EscalationEventOut)
def update_escalation_status(
    event_id: uuid.UUID,
    payload: EscalationEventStatusUpdate,
    current_user: User = Depends(require_roles(*_ESCALATION_VIEW_ROLES)),
    db: Session = Depends(get_db),
) -> EscalationEventOut:
    ev = automation_service.update_escalation_event_status(db, current_user, event_id, payload.status)
    return EscalationEventOut.model_validate(ev)


# --- Email Channel Status & Logs ---


@router.get("/smtp-status", response_model=SmtpStatusOut)
def get_smtp_status(
    _: User = Depends(require_roles(*_ADMIN_ROLES)),
    settings: Settings = Depends(get_settings),
) -> SmtpStatusOut:
    configured = email_service.is_smtp_configured(settings)
    return SmtpStatusOut(
        configured=configured,
        smtp_host=settings.smtp_host.strip() if configured else None,
        smtp_port=settings.smtp_port if configured else None,
        from_email=settings.smtp_from_email.strip() if configured else None,
        business_timezone=settings.business_timezone,
        scheduler_enabled=settings.automation_scheduler_enabled,
    )


@router.get("/email-logs", response_model=PaginatedResponse[EmailDeliveryLogOut])
def list_email_logs(
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles(*_ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[EmailDeliveryLogOut]:
    stmt = (
        select(EmailDeliveryLog)
        .where(EmailDeliveryLog.organization_id == current_user.organization_id)
        .order_by(EmailDeliveryLog.created_at.desc())
    )
    if status_filter:
        stmt = stmt.where(EmailDeliveryLog.status == status_filter)
    items, total, total_pages = paginate_select(db, stmt, page, page_size)
    return PaginatedResponse(
        items=[EmailDeliveryLogOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )

