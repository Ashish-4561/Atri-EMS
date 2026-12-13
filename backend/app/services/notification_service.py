from __future__ import annotations

from datetime import datetime, timezone
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.automation import (
    Notification,
    NotificationCategory,
    NotificationPreference,
    NotificationType,
)
from app.models.branch import Branch
from app.models.employee import Employee, UserBranchScope
from app.models.role import Role, RoleCode
from app.models.user import User
from app.schemas.automation import NotificationPreferenceUpdate
from app.services import audit_service, email_service
from app.services.errors import ForbiddenError, NotFoundError
from app.services.pagination import paginate_select


def get_or_create_preferences(db: Session, user_id: uuid.UUID) -> NotificationPreference:
    pref = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == user_id)
    )
    if pref is None:
        pref = NotificationPreference(user_id=user_id)
        db.add(pref)
        db.flush()
    return pref


def update_preferences(
    db: Session,
    actor: User,
    payload: NotificationPreferenceUpdate,
) -> NotificationPreference:
    pref = get_or_create_preferences(db, actor.id)
    updates = payload.model_dump(exclude_unset=True)
    before = {field: getattr(pref, field) for field in updates}
    for field, val in updates.items():
        setattr(pref, field, val)

    audit_service.record_audit(
        db,
        event_type="notification_preference.updated",
        entity_type="notification_preference",
        entity_id=pref.id,
        actor=actor,
        branch_id=actor.employee.branch_id if actor.employee else None,
        department_id=actor.employee.department_id if actor.employee else None,
        description=f"Updated notification preferences for {actor.email}",
        changes={"before": before, "after": updates},
    )
    db.commit()
    db.refresh(pref)
    return pref


def _preference_allows(pref: NotificationPreference, category: str, ntype: str) -> bool:
    if not pref.in_app_enabled:
        return False
    if "reminder" in ntype or "deadline" in ntype:
        return pref.notify_reminders
    if category == NotificationCategory.TASKS.value:
        return pref.notify_task_events
    if category == NotificationCategory.CHECKLISTS.value:
        return pref.notify_checklist_events
    if category == NotificationCategory.VERIFICATION.value:
        return pref.notify_verification_events
    if category == NotificationCategory.FMS.value:
        return pref.notify_fms_events
    return True


def notify_user(
    db: Session,
    *,
    recipient_user_id: uuid.UUID,
    notification_type: NotificationType | str,
    category: NotificationCategory | str,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    is_mandatory: bool = False,
    settings: Settings | None = None,
    email_template_key: str | None = None,
    email_dedupe_key: str | None = None,
) -> Notification | None:
    """Create an in-app notification honoring preferences & optionally dispatch SMTP email."""
    user = db.get(User, recipient_user_id)
    if user is None or not user.is_active:
        return None

    type_val = (
        notification_type.value
        if isinstance(notification_type, NotificationType)
        else str(notification_type)
    )
    cat_val = (
        category.value if isinstance(category, NotificationCategory) else str(category)
    )

    pref = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == recipient_user_id)
    )
    if pref is not None and not is_mandatory and not _preference_allows(pref, cat_val, type_val):
        return None

    notif = Notification(
        organization_id=user.organization_id,
        recipient_user_id=recipient_user_id,
        notification_type=type_val,
        category=cat_val,
        title=title[:220],
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
        is_mandatory=is_mandatory,
    )
    db.add(notif)
    db.flush()

    if email_template_key:
        cfg = settings or get_settings()
        try:
            with db.begin_nested():
                email_service.send_notification_email(
                    db,
                    cfg,
                    recipient_user=user,
                    template_key=email_template_key,
                    title=title,
                    message=message,
                    dedupe_key=email_dedupe_key,
                    is_mandatory=is_mandatory,
                )
        except Exception:
            # Failed optional email delivery must never abort caller business transactions.
            pass

    return notif


def resolve_scoped_manager_user_ids(
    db: Session,
    *,
    organization_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    role_codes: tuple[str, ...] = (
        RoleCode.BRANCH_MANAGER.value,
        RoleCode.DEPARTMENT_MANAGER.value,
        RoleCode.ADMIN.value,
    ),
    exclude_user_id: uuid.UUID | None = None,
) -> list[uuid.UUID]:
    """Find active manager user IDs matching the organization, branch, and department scope."""
    resolved_org_id = organization_id
    if resolved_org_id is None and branch_id is not None:
        branch_obj = db.get(Branch, branch_id)
        if branch_obj is not None:
            resolved_org_id = branch_obj.organization_id
    if resolved_org_id is None:
        return []

    stmt = (
        select(User)
        .join(Role, User.role_id == Role.id)
        .where(
            User.is_active.is_(True),
            User.organization_id == resolved_org_id,
            Role.code.in_(role_codes),
        )
    )
    candidates = list(db.scalars(stmt).unique().all())
    matched: list[uuid.UUID] = []
    for u in candidates:
        if exclude_user_id is not None and u.id == exclude_user_id:
            continue
        rc = u.role.code
        if rc == RoleCode.SUPER_ADMIN.value:
            matched.append(u.id)
            continue
        scoped_branches = {sc.branch_id for sc in u.branch_scopes}
        if u.employee is not None:
            scoped_branches.add(u.employee.branch_id)
        if branch_id is not None and branch_id not in scoped_branches:
            continue
        if (
            rc == RoleCode.DEPARTMENT_MANAGER.value
            and department_id is not None
            and u.employee is not None
            and u.employee.department_id != department_id
        ):
            continue
        matched.append(u.id)
    return matched


def resolve_user_id_for_employee(db: Session, employee_id: uuid.UUID | None) -> uuid.UUID | None:
    if employee_id is None:
        return None
    emp = db.get(Employee, employee_id)
    return emp.user_id if emp and emp.is_active else None


def list_notifications(
    db: Session,
    actor: User,
    *,
    category: NotificationCategory | None = None,
    notification_type: str | None = None,
    is_read: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Notification], int, int]:
    stmt = (
        select(Notification)
        .where(Notification.recipient_user_id == actor.id)
        .order_by(Notification.created_at.desc())
    )
    if category is not None:
        stmt = stmt.where(Notification.category == category.value)
    if notification_type:
        stmt = stmt.where(Notification.notification_type == notification_type.strip())
    if is_read is not None:
        stmt = stmt.where(Notification.is_read.is_(is_read))
    return paginate_select(db, stmt, page, page_size)


def get_unread_count(db: Session, actor: User) -> int:
    cnt = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.recipient_user_id == actor.id,
            Notification.is_read.is_(False),
        )
    )
    return int(cnt or 0)


def mark_notification_read(
    db: Session,
    actor: User,
    notification_id: uuid.UUID,
) -> Notification:
    notif = db.get(Notification, notification_id)
    if notif is None:
        raise NotFoundError("Notification not found.")
    if notif.recipient_user_id != actor.id:
        raise ForbiddenError("You can only manage your own notifications.")
    if not notif.is_read:
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(notif)
    return notif


def mark_all_notifications_read(db: Session, actor: User) -> int:
    now = datetime.now(timezone.utc)
    res = db.execute(
        update(Notification)
        .where(Notification.recipient_user_id == actor.id, Notification.is_read.is_(False))
        .values(is_read=True, read_at=now)
    )
    db.commit()
    return int(res.rowcount or 0)

