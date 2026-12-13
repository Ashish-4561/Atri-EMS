from __future__ import annotations

from datetime import date, datetime, timezone
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.automation import NotificationCategory, NotificationType
from app.models.branch import Branch
from app.models.checklist import (
    ChecklistInstance,
    ChecklistInstanceItem,
    ChecklistInstanceStatus,
    ChecklistTemplate,
    ChecklistTemplateItem,
)
from app.models.department import Department
from app.models.employee import Employee
from app.models.role import RoleCode
from app.models.task_session import TaskSession
from app.models.user import User
from app.schemas.checklists import (
    ChecklistGenerateRequest,
    ChecklistInstanceItemToggle,
    ChecklistInstanceOut,
    ChecklistTemplateCreate,
    ChecklistTemplateItemCreate,
    ChecklistTemplateItemUpdate,
    ChecklistTemplateUpdate,
)
from app.services import audit_service, notification_service
from app.services.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.services.organization_service import get_accessible_branch_ids
from app.services.pagination import paginate_select


def _assert_template_write_scope(
    actor: User,
    branch_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
) -> None:
    role_code = actor.role.code
    if role_code == RoleCode.SUPER_ADMIN.value:
        return
    if role_code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees are not authorized to manage checklist templates.")
    if role_code == RoleCode.ADMIN.value:
        if branch_id is not None:
            allowed = get_accessible_branch_ids(actor) or set()
            if branch_id not in allowed:
                raise ForbiddenError("Branch is outside your assigned scope.")
        return
    if role_code == RoleCode.BRANCH_MANAGER.value:
        allowed = get_accessible_branch_ids(actor) or set()
        if branch_id is None or branch_id not in allowed:
            raise ForbiddenError("Branch Managers can only manage templates for their assigned branches.")
        return
    if role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            raise ForbiddenError("Department Manager must be linked to an employee profile.")
        if branch_id != actor.employee.branch_id or department_id != actor.employee.department_id:
            raise ForbiddenError("Department Managers can only manage templates for their own branch and department.")


def _validate_template_relations(
    db: Session,
    *,
    organization_id: uuid.UUID,
    branch_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
) -> None:
    if branch_id is not None:
        b = db.get(Branch, branch_id)
        if b is None or b.organization_id != organization_id:
            raise NotFoundError("Selected branch not found.")
    if department_id is not None:
        d = db.get(Department, department_id)
        if d is None or d.organization_id != organization_id:
            raise NotFoundError("Selected department not found.")
    if session_id is not None:
        s = db.get(TaskSession, session_id)
        if s is None or s.organization_id != organization_id:
            raise NotFoundError("Selected session not found.")


def list_templates(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ChecklistTemplate], int, int]:
    stmt = (
        select(ChecklistTemplate)
        .where(ChecklistTemplate.organization_id == actor.organization_id)
        .order_by(ChecklistTemplate.title.asc())
    )
    role_code = actor.role.code

    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        stmt = stmt.where(
            or_(ChecklistTemplate.branch_id.is_(None), ChecklistTemplate.branch_id.in_(allowed))
        )
    elif role_code in (RoleCode.DEPARTMENT_MANAGER.value, RoleCode.EMPLOYEE.value):
        if actor.employee is None:
            return [], 0, 1
        stmt = stmt.where(
            or_(
                ChecklistTemplate.branch_id.is_(None),
                ChecklistTemplate.branch_id == actor.employee.branch_id,
            ),
            or_(
                ChecklistTemplate.department_id.is_(None),
                ChecklistTemplate.department_id == actor.employee.department_id,
            ),
        )

    if branch_id is not None:
        stmt = stmt.where(ChecklistTemplate.branch_id == branch_id)
    if department_id is not None:
        stmt = stmt.where(ChecklistTemplate.department_id == department_id)
    if is_active is not None:
        stmt = stmt.where(ChecklistTemplate.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(ChecklistTemplate.code.ilike(pattern), ChecklistTemplate.title.ilike(pattern))
        )

    return paginate_select(db, stmt, page, page_size)


def get_template(
    db: Session,
    template_id: uuid.UUID,
    actor: User | None = None,
) -> ChecklistTemplate:
    template = db.get(ChecklistTemplate, template_id)
    if template is None or (actor is not None and template.organization_id != actor.organization_id):
        raise NotFoundError("Checklist template not found.")
    return template


def create_template(
    db: Session,
    actor: User,
    payload: ChecklistTemplateCreate,
) -> ChecklistTemplate:
    _validate_template_relations(
        db,
        organization_id=actor.organization_id,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        session_id=payload.session_id,
    )
    _assert_template_write_scope(actor, payload.branch_id, payload.department_id)

    if (
        db.scalar(
            select(ChecklistTemplate).where(
                ChecklistTemplate.organization_id == actor.organization_id,
                ChecklistTemplate.code == payload.code,
            )
        )
        is not None
    ):
        raise ConflictError(f"Checklist template code '{payload.code}' already exists.")

    template = ChecklistTemplate(
        organization_id=actor.organization_id,
        code=payload.code,
        title=payload.title,
        description=payload.description,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        session_id=payload.session_id,
        is_active=payload.is_active,
        created_by_user_id=actor.id,
    )
    db.add(template)
    db.flush()

    for idx, item_data in enumerate(payload.items):
        db.add(
            ChecklistTemplateItem(
                template_id=template.id,
                title=item_data.title,
                description=item_data.description,
                sort_order=item_data.sort_order or (idx + 1),
                is_required=item_data.is_required,
                is_active=item_data.is_active,
            )
        )

    audit_service.record_audit(
        db,
        event_type="checklist_template.created",
        entity_type="checklist_template",
        entity_id=template.id,
        actor=actor,
        branch_id=template.branch_id,
        department_id=template.department_id,
        description=f"Created checklist template {template.title} ({template.code})",
        changes={
            "after": {
                "code": template.code,
                "title": template.title,
                "branch_id": str(template.branch_id) if template.branch_id else None,
                "department_id": str(template.department_id) if template.department_id else None,
                "item_count": len(payload.items),
            }
        },
    )

    db.commit()
    db.refresh(template)
    return template


def update_template(
    db: Session,
    actor: User,
    template_id: uuid.UUID,
    payload: ChecklistTemplateUpdate,
) -> ChecklistTemplate:
    template = get_template(db, template_id, actor=actor)
    _assert_template_write_scope(actor, template.branch_id, template.department_id)

    updates = payload.model_dump(exclude_unset=True)
    clear_branch = updates.pop("clear_branch", False)
    clear_department = updates.pop("clear_department", False)
    clear_session = updates.pop("clear_session", False)

    target_branch = None if clear_branch else updates.get("branch_id", template.branch_id)
    target_dept = None if clear_department else updates.get("department_id", template.department_id)
    target_session = None if clear_session else updates.get("session_id", template.session_id)

    _validate_template_relations(
        db,
        organization_id=actor.organization_id,
        branch_id=target_branch,
        department_id=target_dept,
        session_id=target_session,
    )
    _assert_template_write_scope(actor, target_branch, target_dept)

    if "code" in updates and updates["code"] != template.code:
        if (
            db.scalar(
                select(ChecklistTemplate).where(
                    ChecklistTemplate.organization_id == actor.organization_id,
                    ChecklistTemplate.code == updates["code"],
                )
            )
            is not None
        ):
            raise ConflictError(f"Checklist template code '{updates['code']}' already exists.")

    before_snapshot = {
        "code": template.code,
        "title": template.title,
        "description": template.description,
        "is_active": template.is_active,
        "branch_id": str(template.branch_id) if template.branch_id else None,
        "department_id": str(template.department_id) if template.department_id else None,
        "session_id": str(template.session_id) if template.session_id else None,
    }

    for field in ("code", "title", "description", "is_active"):
        if field in updates:
            setattr(template, field, updates[field])

    template.branch_id = target_branch
    template.department_id = target_dept
    template.session_id = target_session

    audit_service.record_audit(
        db,
        event_type="checklist_template.updated",
        entity_type="checklist_template",
        entity_id=template.id,
        actor=actor,
        branch_id=template.branch_id,
        department_id=template.department_id,
        description=f"Updated checklist template {template.title} ({template.code})",
        changes={
            "before": before_snapshot,
            "after": {
                "code": template.code,
                "title": template.title,
                "description": template.description,
                "is_active": template.is_active,
                "branch_id": str(template.branch_id) if template.branch_id else None,
                "department_id": str(template.department_id) if template.department_id else None,
                "session_id": str(template.session_id) if template.session_id else None,
            },
        },
    )

    db.commit()
    db.refresh(template)
    return template


def add_template_item(
    db: Session,
    actor: User,
    template_id: uuid.UUID,
    payload: ChecklistTemplateItemCreate,
) -> ChecklistTemplateItem:
    template = get_template(db, template_id, actor=actor)
    _assert_template_write_scope(actor, template.branch_id, template.department_id)

    sort_order = payload.sort_order or (len(template.items) + 1)
    item = ChecklistTemplateItem(
        template_id=template.id,
        title=payload.title,
        description=payload.description,
        sort_order=sort_order,
        is_required=payload.is_required,
        is_active=payload.is_active,
    )
    db.add(item)
    db.flush()
    audit_service.record_audit(
        db,
        event_type="checklist_template_item.created",
        entity_type="checklist_template",
        entity_id=template.id,
        actor=actor,
        branch_id=template.branch_id,
        department_id=template.department_id,
        description=f"Added checklist item '{item.title}' to template {template.code}",
        changes={"item_id": str(item.id), "title": item.title, "is_required": item.is_required},
    )
    db.commit()
    db.refresh(item)
    return item


def update_template_item(
    db: Session,
    actor: User,
    template_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ChecklistTemplateItemUpdate,
) -> ChecklistTemplateItem:
    template = get_template(db, template_id, actor=actor)
    _assert_template_write_scope(actor, template.branch_id, template.department_id)

    item = db.get(ChecklistTemplateItem, item_id)
    if item is None or item.template_id != template.id:
        raise NotFoundError("Checklist template item not found.")

    item_updates = payload.model_dump(exclude_unset=True)
    before_item = {field: getattr(item, field) for field in item_updates}
    for field, value in item_updates.items():
        setattr(item, field, value)

    audit_service.record_audit(
        db,
        event_type="checklist_template_item.updated",
        entity_type="checklist_template",
        entity_id=template.id,
        actor=actor,
        branch_id=template.branch_id,
        department_id=template.department_id,
        description=f"Updated checklist item '{item.title}' on template {template.code}",
        changes={"item_id": str(item.id), "before": before_item, "after": item_updates},
    )

    db.commit()
    db.refresh(item)
    return item


# --- Checklist Instances ---


def serialize_checklist_instance(instance: ChecklistInstance) -> ChecklistInstanceOut:
    total_items = len(instance.items)
    completed_items = sum(1 for item in instance.items if item.is_completed)
    progress_percent = round((completed_items / total_items) * 100) if total_items > 0 else 0
    return ChecklistInstanceOut(
        id=instance.id,
        template_id=instance.template_id,
        branch_id=instance.branch_id,
        department_id=instance.department_id,
        session_id=instance.session_id,
        assigned_employee_id=instance.assigned_employee_id,
        scheduled_date=instance.scheduled_date,
        status=ChecklistInstanceStatus(instance.status),
        created_at=instance.created_at,
        updated_at=instance.updated_at,
        template=instance.template,
        branch=instance.branch,
        department=instance.department,
        session=instance.session,
        assigned_employee=instance.assigned_employee,
        items=instance.items,
        total_items=total_items,
        completed_items=completed_items,
        progress_percent=progress_percent,
    )


def _assert_instance_read_scope(actor: User, instance: ChecklistInstance) -> None:
    role_code = actor.role.code
    if role_code == RoleCode.SUPER_ADMIN.value:
        return
    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        if instance.branch_id not in allowed:
            raise ForbiddenError("Checklist belongs to an unassigned branch.")
        return
    if role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None or instance.branch_id != actor.employee.branch_id:
            raise ForbiddenError("Checklist belongs to another branch.")
        if (
            instance.department_id is not None
            and instance.department_id != actor.employee.department_id
        ):
            raise ForbiddenError("Checklist belongs to another department.")
        return
    if actor.employee is None:
        raise ForbiddenError("Employee profile is not linked.")
    if instance.assigned_employee_id is not None:
        if instance.assigned_employee_id != actor.employee.id:
            raise ForbiddenError("Checklist is assigned to another employee.")
    elif instance.branch_id != actor.employee.branch_id:
        raise ForbiddenError("Checklist belongs to another branch.")


def list_instances(
    db: Session,
    actor: User,
    *,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    scheduled_date: date | None = None,
    status: ChecklistInstanceStatus | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ChecklistInstance], int, int]:
    stmt = (
        select(ChecklistInstance)
        .where(ChecklistInstance.organization_id == actor.organization_id)
        .order_by(
            ChecklistInstance.scheduled_date.desc(),
            ChecklistInstance.created_at.desc(),
        )
    )
    role_code = actor.role.code

    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor) or set()
        if not allowed:
            return [], 0, 1
        stmt = stmt.where(ChecklistInstance.branch_id.in_(allowed))
    elif role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            return [], 0, 1
        stmt = stmt.where(
            ChecklistInstance.branch_id == actor.employee.branch_id,
            or_(
                ChecklistInstance.department_id.is_(None),
                ChecklistInstance.department_id == actor.employee.department_id,
            ),
        )
    elif role_code == RoleCode.EMPLOYEE.value:
        if actor.employee is None:
            return [], 0, 1
        stmt = stmt.where(
            ChecklistInstance.branch_id == actor.employee.branch_id,
            or_(
                ChecklistInstance.assigned_employee_id == actor.employee.id,
                (
                    ChecklistInstance.assigned_employee_id.is_(None)
                    & or_(
                        ChecklistInstance.department_id.is_(None),
                        ChecklistInstance.department_id == actor.employee.department_id,
                    )
                ),
            ),
        )

    if branch_id is not None:
        stmt = stmt.where(ChecklistInstance.branch_id == branch_id)
    if department_id is not None:
        stmt = stmt.where(ChecklistInstance.department_id == department_id)
    if scheduled_date is not None:
        stmt = stmt.where(ChecklistInstance.scheduled_date == scheduled_date)
    if status is not None:
        stmt = stmt.where(ChecklistInstance.status == status.value)

    return paginate_select(db, stmt, page, page_size)


def get_instance(db: Session, actor: User, instance_id: uuid.UUID) -> ChecklistInstance:
    instance = db.get(ChecklistInstance, instance_id)
    if instance is None or instance.organization_id != actor.organization_id:
        raise NotFoundError("Checklist instance not found.")
    _assert_instance_read_scope(actor, instance)
    return instance


def generate_checklist_instance(
    db: Session,
    actor: User,
    payload: ChecklistGenerateRequest,
) -> ChecklistInstance:
    template = get_template(db, payload.template_id, actor=actor)
    if not template.is_active:
        raise BadRequestError("Cannot generate daily checklist from an inactive template.")

    target_branch_id = payload.branch_id or template.branch_id
    if target_branch_id is None:
        raise BadRequestError("branch_id is required when generating from a global checklist template.")
    if template.branch_id is not None and template.branch_id != target_branch_id:
        raise BadRequestError("Target branch does not match the template's assigned branch.")

    branch = db.get(Branch, target_branch_id)
    if branch is None or branch.organization_id != actor.organization_id or not branch.is_active:
        raise BadRequestError("Target branch must exist and be active.")

    _assert_template_write_scope(actor, target_branch_id, template.department_id)

    if payload.assigned_employee_id is not None:
        emp = db.get(Employee, payload.assigned_employee_id)
        if emp is None or emp.organization_id != actor.organization_id:
            raise NotFoundError("Assigned employee not found.")
        if emp.branch_id != target_branch_id:
            raise BadRequestError("Assigned employee must belong to the selected branch.")
        if template.department_id is not None and emp.department_id != template.department_id:
            raise BadRequestError("Assigned employee must belong to the template's department.")

    existing = db.scalar(
        select(ChecklistInstance).where(
            ChecklistInstance.template_id == template.id,
            ChecklistInstance.branch_id == target_branch_id,
            ChecklistInstance.scheduled_date == payload.scheduled_date,
        )
    )
    if existing is not None:
        raise ConflictError(
            "A daily checklist instance already exists for this template, branch, and date."
        )

    active_items = [item for item in template.items if item.is_active]
    if not active_items:
        raise BadRequestError("Checklist template must have at least one active item before generating.")

    instance = ChecklistInstance(
        organization_id=actor.organization_id,
        template_id=template.id,
        branch_id=target_branch_id,
        department_id=template.department_id,
        session_id=template.session_id,
        assigned_employee_id=payload.assigned_employee_id,
        scheduled_date=payload.scheduled_date,
        status=ChecklistInstanceStatus.PENDING.value,
        generated_by_user_id=actor.id,
    )
    db.add(instance)
    db.flush()

    for tmpl_item in active_items:
        db.add(
            ChecklistInstanceItem(
                instance_id=instance.id,
                template_item_id=tmpl_item.id,
                title=tmpl_item.title,
                description=tmpl_item.description,
                sort_order=tmpl_item.sort_order,
                is_required=tmpl_item.is_required,
                is_completed=False,
            )
        )

    audit_service.record_audit(
        db,
        event_type="checklist_instance.generated",
        entity_type="checklist_instance",
        entity_id=instance.id,
        actor=actor,
        branch_id=instance.branch_id,
        department_id=instance.department_id,
        description=f"Generated daily checklist for {template.title} on {instance.scheduled_date}",
        changes={
            "template_id": str(template.id),
            "scheduled_date": str(instance.scheduled_date),
            "assigned_employee_id": (
                str(instance.assigned_employee_id) if instance.assigned_employee_id else None
            ),
            "item_count": len(active_items),
        },
    )

    if instance.assigned_employee_id is not None:
        rec_uid = notification_service.resolve_user_id_for_employee(
            db, instance.assigned_employee_id
        )
        if rec_uid is not None and rec_uid != actor.id:
            notification_service.notify_user(
                db,
                recipient_user_id=rec_uid,
                notification_type=NotificationType.CHECKLIST_ASSIGNED,
                category=NotificationCategory.CHECKLISTS,
                title=f"Daily Checklist Assigned: {template.title}",
                message=f"Checklist '{template.title}' is ready for {instance.scheduled_date}.",
                entity_type="checklist_instance",
                entity_id=instance.id,
            )

    db.commit()
    db.refresh(instance)
    return instance


def toggle_instance_item(
    db: Session,
    actor: User,
    instance_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ChecklistInstanceItemToggle,
) -> ChecklistInstance:
    instance = get_instance(db, actor, instance_id)
    target_item = next((i for i in instance.items if i.id == item_id), None)
    if target_item is None:
        raise NotFoundError("Checklist item not found.")

    target_item.is_completed = payload.is_completed
    target_item.notes = payload.notes
    if payload.is_completed:
        target_item.completed_at = datetime.now(timezone.utc)
        target_item.completed_by_user_id = actor.id
    else:
        target_item.completed_at = None
        target_item.completed_by_user_id = None

    total = len(instance.items)
    completed = sum(1 for item in instance.items if item.is_completed)
    if total > 0 and completed == total:
        instance.status = ChecklistInstanceStatus.COMPLETED.value
    elif completed > 0:
        instance.status = ChecklistInstanceStatus.IN_PROGRESS.value
    else:
        instance.status = ChecklistInstanceStatus.PENDING.value

    audit_service.record_audit(
        db,
        event_type="checklist_item.toggled",
        entity_type="checklist_instance",
        entity_id=instance.id,
        actor=actor,
        branch_id=instance.branch_id,
        department_id=instance.department_id,
        description=f"Marked checklist item '{target_item.title}' as {'completed' if payload.is_completed else 'pending'}",
        changes={
            "item_id": str(target_item.id),
            "is_completed": payload.is_completed,
            "instance_status": instance.status,
            "completed_count": completed,
            "total_count": total,
        },
    )

    db.commit()
    db.refresh(instance)
    return instance
