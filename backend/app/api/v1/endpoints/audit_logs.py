from __future__ import annotations

from datetime import date
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.verification_audit import AuditLogOut
from app.services import audit_service

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])

_AUDIT_ROLES = (
    RoleCode.SUPER_ADMIN,
    RoleCode.ADMIN,
    RoleCode.BRANCH_MANAGER,
    RoleCode.DEPARTMENT_MANAGER,
)


@router.get("", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    search: str | None = Query(default=None, max_length=150),
    event_type: str | None = Query(default=None, max_length=60),
    entity_type: str | None = Query(default=None, max_length=50),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles(*_AUDIT_ROLES)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogOut]:
    items, total, total_pages = audit_service.list_audit_logs(
        db,
        current_user,
        search=search,
        event_type=event_type,
        entity_type=entity_type,
        branch_id=branch_id,
        department_id=department_id,
        date_from=date_from,
        date_to=date_to,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[AuditLogOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{audit_id}", response_model=AuditLogOut)
def get_audit_log(
    audit_id: uuid.UUID,
    current_user: User = Depends(require_roles(*_AUDIT_ROLES)),
    db: Session = Depends(get_db),
) -> AuditLogOut:
    entry = audit_service.get_audit_log(db, current_user, audit_id)
    return AuditLogOut.model_validate(entry)
