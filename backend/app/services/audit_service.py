from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.role import RoleCode
from app.models.user import User
from app.services.errors import ForbiddenError, NotFoundError
from app.services.organization_service import get_accessible_branch_ids
from app.services.pagination import paginate_select

_SENSITIVE_KEY_TOKENS = ("password", "token", "secret", "hash", "authorization")


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(tok in lowered for tok in _SENSITIVE_KEY_TOKENS)


def sanitize_audit_data(data: Any) -> Any:
    """Strip sensitive authentication keys and convert non-JSON primitives to strings."""
    if isinstance(data, dict):
        cleaned: dict[str, Any] = {}
        for k, v in data.items():
            key_str = str(k)
            if _is_sensitive_key(key_str):
                cleaned[key_str] = "[REDACTED]"
            else:
                cleaned[key_str] = sanitize_audit_data(v)
        return cleaned
    if isinstance(data, (list, tuple)):
        return [sanitize_audit_data(item) for item in data]
    if isinstance(data, (uuid.UUID, datetime, date, time)):
        return str(data)
    return data


def record_audit(
    db: Session,
    *,
    event_type: str,
    entity_type: str,
    description: str,
    entity_id: uuid.UUID | None = None,
    actor: User | None = None,
    actor_user_id: uuid.UUID | None = None,
    actor_email: str | None = None,
    actor_name: str | None = None,
    organization_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    changes: dict[str, Any] | None = None,
) -> AuditLog:
    """Stage an immutable AuditLog entry within the caller's database transaction."""
    resolved_actor_id = actor.id if actor is not None else actor_user_id
    resolved_email = actor.email if actor is not None else actor_email
    resolved_name = actor.full_name if actor is not None else actor_name
    resolved_org_id = organization_id if organization_id is not None else (
        actor.organization_id if actor is not None else None
    )

    entry = AuditLog(
        organization_id=resolved_org_id,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_user_id=resolved_actor_id,
        actor_email=resolved_email,
        actor_name=resolved_name,
        branch_id=branch_id,
        department_id=department_id,
        description=description,
        changes_json=sanitize_audit_data(changes) if changes is not None else None,
    )
    db.add(entry)
    return entry


def _apply_audit_scope(stmt, actor: User):
    stmt = stmt.where(AuditLog.organization_id == actor.organization_id)
    role_code = actor.role.code
    if role_code == RoleCode.SUPER_ADMIN.value:
        return stmt, False
    if role_code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees are not authorized to access centralized audit logs.")
    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        if not allowed:
            return stmt.where(AuditLog.actor_user_id == actor.id), False
        return (
            stmt.where(
                or_(
                    AuditLog.branch_id.in_(allowed),
                    AuditLog.actor_user_id == actor.id,
                )
            ),
            False,
        )
    if role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            return stmt.where(AuditLog.actor_user_id == actor.id), False
        return (
            stmt.where(
                or_(
                    (AuditLog.branch_id == actor.employee.branch_id)
                    & (AuditLog.department_id == actor.employee.department_id),
                    AuditLog.actor_user_id == actor.id,
                )
            ),
            False,
        )
    return stmt, True


def list_audit_logs(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    event_type: str | None = None,
    entity_type: str | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[AuditLog], int, int]:
    order_col = AuditLog.created_at.asc() if sort_order == "asc" else AuditLog.created_at.desc()
    stmt = select(AuditLog).order_by(order_col)
    stmt, empty = _apply_audit_scope(stmt, actor)
    if empty:
        return [], 0, 1

    if event_type:
        stmt = stmt.where(AuditLog.event_type == event_type.strip())
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type.strip())
    if branch_id is not None:
        stmt = stmt.where(AuditLog.branch_id == branch_id)
    if department_id is not None:
        stmt = stmt.where(AuditLog.department_id == department_id)
    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        stmt = stmt.where(AuditLog.created_at >= start_dt)
    if date_to is not None:
        end_dt = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        stmt = stmt.where(AuditLog.created_at <= end_dt)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                AuditLog.actor_name.ilike(pattern),
                AuditLog.actor_email.ilike(pattern),
                AuditLog.description.ilike(pattern),
                AuditLog.event_type.ilike(pattern),
            )
        )

    return paginate_select(db, stmt, page, page_size)


def get_audit_log(db: Session, actor: User, audit_id: uuid.UUID) -> AuditLog:
    if actor.role.code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees are not authorized to access centralized audit logs.")

    log = db.get(AuditLog, audit_id)
    if log is None or log.organization_id != actor.organization_id:
        raise NotFoundError("Audit record not found.")

    role_code = actor.role.code
    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        if log.actor_user_id != actor.id and (log.branch_id is None or log.branch_id not in allowed):
            raise ForbiddenError("Audit record is outside your branch scope.")
    elif role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            if log.actor_user_id != actor.id:
                raise ForbiddenError("Audit record is outside your scope.")
        elif log.actor_user_id != actor.id and (
            log.branch_id != actor.employee.branch_id
            or log.department_id != actor.employee.department_id
        ):
            raise ForbiddenError("Audit record is outside your department scope.")

    return log
