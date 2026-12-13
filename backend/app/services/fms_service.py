from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import uuid

from fastapi import UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.automation import NotificationCategory, NotificationType
from app.models.branch import Branch
from app.models.department import Department
from app.models.employee import Employee
from app.models.fms import (
    FmsFlowCategory,
    FmsFlowInstance,
    FmsFlowStatus,
    FmsFlowTemplate,
    FmsFormFieldType,
    FmsStageAttachment,
    FmsStageInstance,
    FmsStageStatus,
    FmsStageTemplate,
)
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.fms import (
    FmsFlowInstanceCreate,
    FmsFlowStatusUpdate,
    FmsFlowTemplateCreate,
    FmsFlowTemplateUpdate,
    FmsStageAssignPayload,
    FmsStageCompletePayload,
)
from app.services import audit_service, notification_service
from app.services.attachment_service import (
    _ALLOWED_EXTENSIONS,
    _detect_verified_format,
    _resolve_upload_root,
)
from app.services.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.services.organization_service import get_accessible_branch_ids
from app.services.pagination import paginate_select

_MANAGER_ROLES = {
    RoleCode.SUPER_ADMIN.value,
    RoleCode.ADMIN.value,
    RoleCode.BRANCH_MANAGER.value,
    RoleCode.DEPARTMENT_MANAGER.value,
}


def _generate_flow_number() -> str:
    return f"FMS-{uuid.uuid4().hex[:8].upper()}"


def _assert_template_write_scope(actor: User, branch_id: uuid.UUID | None) -> None:
    role_code = actor.role.code
    if role_code == RoleCode.SUPER_ADMIN.value:
        return
    if role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        if branch_id is None:
            raise ForbiddenError("Only Super Admin can create or edit global organization templates.")
        allowed = get_accessible_branch_ids(actor) or set()
        if branch_id not in allowed:
            raise ForbiddenError("You do not have access to this branch.")
        return
    raise ForbiddenError("You are not authorized to manage FMS flow templates.")


def _validate_stage_templates(db: Session, stages, *, organization_id: uuid.UUID) -> None:
    seen_orders: set[int] = set()
    for st in stages:
        if st.step_order in seen_orders:
            raise BadRequestError(f"Duplicate step_order {st.step_order} in flow stages.")
        seen_orders.add(st.step_order)
        if st.department_id is not None:
            dept = db.get(Department, st.department_id)
            if dept is None or dept.organization_id != organization_id or not dept.is_active:
                raise BadRequestError("Stage department must exist and be active.")
        seen_keys: set[str] = set()
        for fld in st.form_fields_json:
            if fld.key in seen_keys:
                raise BadRequestError(
                    f"Duplicate form field key '{fld.key}' in stage {st.step_order}."
                )
            seen_keys.add(fld.key)


# --- Flow Templates ---


def list_flow_templates(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    category: FmsFlowCategory | None = None,
    branch_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[FmsFlowTemplate], int, int]:
    stmt = (
        select(FmsFlowTemplate)
        .where(FmsFlowTemplate.organization_id == actor.organization_id)
        .order_by(FmsFlowTemplate.name.asc())
    )
    allowed = get_accessible_branch_ids(actor)
    if allowed is not None:
        stmt = stmt.where(
            or_(
                FmsFlowTemplate.branch_id.is_(None),
                FmsFlowTemplate.branch_id.in_(allowed),
            )
        )
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(FmsFlowTemplate.code.ilike(pattern), FmsFlowTemplate.name.ilike(pattern))
        )
    if category is not None:
        stmt = stmt.where(FmsFlowTemplate.category == category.value)
    if branch_id is not None:
        stmt = stmt.where(FmsFlowTemplate.branch_id == branch_id)
    if is_active is not None:
        stmt = stmt.where(FmsFlowTemplate.is_active == is_active)

    return paginate_select(db, stmt, page, page_size)


def get_flow_template(db: Session, actor: User, template_id: uuid.UUID) -> FmsFlowTemplate:
    tmpl = db.get(FmsFlowTemplate, template_id)
    if tmpl is None or tmpl.organization_id != actor.organization_id:
        raise NotFoundError("FMS flow template not found.")
    allowed = get_accessible_branch_ids(actor)
    if allowed is not None and tmpl.branch_id is not None and tmpl.branch_id not in allowed:
        raise ForbiddenError("You do not have access to this FMS template.")
    return tmpl


def create_flow_template(
    db: Session,
    actor: User,
    payload: FmsFlowTemplateCreate,
) -> FmsFlowTemplate:
    _assert_template_write_scope(actor, payload.branch_id)
    if payload.branch_id is not None:
        branch = db.get(Branch, payload.branch_id)
        if branch is None or branch.organization_id != actor.organization_id or not branch.is_active:
            raise BadRequestError("Selected branch must exist and be active.")

    if (
        db.scalar(
            select(FmsFlowTemplate).where(
                FmsFlowTemplate.organization_id == actor.organization_id,
                FmsFlowTemplate.code == payload.code,
            )
        )
        is not None
    ):
        raise ConflictError(f"FMS template code '{payload.code}' already exists.")

    _validate_stage_templates(db, payload.stages, organization_id=actor.organization_id)

    tmpl = FmsFlowTemplate(
        organization_id=actor.organization_id,
        code=payload.code,
        name=payload.name,
        category=payload.category.value,
        description=payload.description,
        branch_id=payload.branch_id,
        is_active=payload.is_active,
        created_by_user_id=actor.id,
    )
    db.add(tmpl)
    db.flush()

    sorted_stages = sorted(payload.stages, key=lambda s: s.step_order)
    for idx, st in enumerate(sorted_stages, start=1):
        db.add(
            FmsStageTemplate(
                template_id=tmpl.id,
                step_order=idx,
                name=st.name,
                description=st.description,
                owner_role_code=st.owner_role_code.value if st.owner_role_code else None,
                department_id=st.department_id,
                sla_hours=st.sla_hours,
                requires_evidence=st.requires_evidence,
                form_fields_json=[fld.model_dump(mode="json") for fld in st.form_fields_json],
            )
        )

    audit_service.record_audit(
        db,
        event_type="fms_template.created",
        entity_type="fms_template",
        entity_id=tmpl.id,
        actor=actor,
        branch_id=tmpl.branch_id,
        description=f"Created FMS template {tmpl.name} ({tmpl.code}) with {len(sorted_stages)} stages",
        changes={
            "after": {
                "code": tmpl.code,
                "name": tmpl.name,
                "category": tmpl.category,
                "stage_count": len(sorted_stages),
            }
        },
    )
    db.commit()
    db.refresh(tmpl)
    return tmpl


def update_flow_template(
    db: Session,
    actor: User,
    template_id: uuid.UUID,
    payload: FmsFlowTemplateUpdate,
) -> FmsFlowTemplate:
    tmpl = get_flow_template(db, actor, template_id)
    _assert_template_write_scope(actor, tmpl.branch_id)

    updates = payload.model_dump(exclude_unset=True)
    clear_branch = updates.pop("clear_branch", False)
    new_branch_id = None if clear_branch else updates.get("branch_id", tmpl.branch_id)
    _assert_template_write_scope(actor, new_branch_id)
    if new_branch_id is not None:
        branch = db.get(Branch, new_branch_id)
        if branch is None or branch.organization_id != actor.organization_id or not branch.is_active:
            raise BadRequestError("Selected branch must exist and be active.")

    if payload.name is not None:
        tmpl.name = payload.name
    if payload.category is not None:
        tmpl.category = payload.category.value
    if "description" in updates:
        tmpl.description = updates["description"]
    if payload.is_active is not None:
        tmpl.is_active = payload.is_active
    tmpl.branch_id = new_branch_id

    if payload.stages is not None:
        _validate_stage_templates(db, payload.stages)
        tmpl.stages.clear()
        db.flush()
        sorted_stages = sorted(payload.stages, key=lambda s: s.step_order)
        for idx, st in enumerate(sorted_stages, start=1):
            tmpl.stages.append(
                FmsStageTemplate(
                    template_id=tmpl.id,
                    step_order=idx,
                    name=st.name,
                    description=st.description,
                    owner_role_code=st.owner_role_code.value if st.owner_role_code else None,
                    department_id=st.department_id,
                    sla_hours=st.sla_hours,
                    requires_evidence=st.requires_evidence,
                    form_fields_json=[fld.model_dump(mode="json") for fld in st.form_fields_json],
                )
            )

    audit_service.record_audit(
        db,
        event_type="fms_template.updated",
        entity_type="fms_template",
        entity_id=tmpl.id,
        actor=actor,
        branch_id=tmpl.branch_id,
        description=f"Updated FMS template {tmpl.name} ({tmpl.code})",
        changes={"after": {"name": tmpl.name, "is_active": tmpl.is_active}},
    )
    db.commit()
    db.refresh(tmpl)
    return tmpl


# --- Flow Instances & Sequential Stage Execution ---


def _assert_flow_read_scope(actor: User, flow: FmsFlowInstance) -> None:
    if flow.organization_id != actor.organization_id:
        raise NotFoundError("FMS flow instance not found.")
    role_code = actor.role.code
    if role_code == RoleCode.SUPER_ADMIN.value:
        return
    allowed = get_accessible_branch_ids(actor)
    if allowed is not None and flow.branch_id not in allowed:
        raise ForbiddenError("You do not have access to this branch flow.")
    if role_code == RoleCode.EMPLOYEE.value:
        if actor.employee is None:
            raise ForbiddenError("Your user account is not linked to an employee profile.")
        emp = actor.employee
        has_stage_match = any(
            st.assigned_employee_id == emp.id
            or (
                st.assigned_employee_id is None
                and st.owner_role_code == RoleCode.EMPLOYEE.value
                and (st.department_id is None or st.department_id == emp.department_id)
            )
            for st in flow.stages
        )
        if not has_stage_match:
            raise ForbiddenError("You are not assigned to any stage of this flow.")


def _assert_flow_manage_scope(actor: User, flow: FmsFlowInstance) -> None:
    if actor.role.code not in _MANAGER_ROLES:
        raise ForbiddenError("Only authorized managers can manage flow configuration.")
    _assert_flow_read_scope(actor, flow)
    if (
        actor.role.code == RoleCode.DEPARTMENT_MANAGER.value
        and actor.employee is not None
        and flow.department_id is not None
        and flow.department_id != actor.employee.department_id
    ):
        raise ForbiddenError("Department Managers can only manage flows in their department.")


def _assert_stage_actor(actor: User, flow: FmsFlowInstance, stage: FmsStageInstance) -> None:
    _assert_flow_read_scope(actor, flow)
    if actor.role.code in (RoleCode.SUPER_ADMIN.value, RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        return
    if actor.role.code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            return
        dept_match = (
            stage.department_id == actor.employee.department_id
            or flow.department_id == actor.employee.department_id
            or (stage.department_id is None and flow.department_id is None)
        )
        if not dept_match:
            raise ForbiddenError("You can only complete stages in your department scope.")
        return

    # Employee checks
    emp = actor.employee
    if emp is None:
        raise ForbiddenError("Your account has no linked employee record.")
    if stage.assigned_employee_id is not None and stage.assigned_employee_id != emp.id:
        raise ForbiddenError("This stage is assigned to another employee.")
    if stage.assigned_employee_id is None:
        if stage.owner_role_code not in (None, RoleCode.EMPLOYEE.value):
            raise ForbiddenError(
                f"This stage requires role '{stage.owner_role_code}' sign-off."
            )
        if stage.department_id is not None and stage.department_id != emp.department_id:
            raise ForbiddenError("This stage belongs to a different department.")


def list_flow_instances(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    template_id: uuid.UUID | None = None,
    category: FmsFlowCategory | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    status: FmsFlowStatus | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[FmsFlowInstance], int, int]:
    stmt = (
        select(FmsFlowInstance)
        .where(FmsFlowInstance.organization_id == actor.organization_id)
        .order_by(FmsFlowInstance.created_at.desc())
    )
    allowed = get_accessible_branch_ids(actor)
    if allowed is not None:
        if not allowed:
            return [], 0, 1
        stmt = stmt.where(FmsFlowInstance.branch_id.in_(allowed))

    role_code = actor.role.code
    if role_code == RoleCode.EMPLOYEE.value:
        if actor.employee is None:
            return [], 0, 1
        emp = actor.employee
        stmt = stmt.where(
            FmsFlowInstance.id.in_(
                select(FmsStageInstance.flow_instance_id).where(
                    or_(
                        FmsStageInstance.assigned_employee_id == emp.id,
                        (
                            FmsStageInstance.assigned_employee_id.is_(None)
                            & (FmsStageInstance.owner_role_code == RoleCode.EMPLOYEE.value)
                            & or_(
                                FmsStageInstance.department_id.is_(None),
                                FmsStageInstance.department_id == emp.department_id,
                            )
                        ),
                    )
                )
            )
        )
    elif role_code == RoleCode.DEPARTMENT_MANAGER.value and actor.employee is not None:
        stmt = stmt.where(
            or_(
                FmsFlowInstance.department_id == actor.employee.department_id,
                FmsFlowInstance.department_id.is_(None),
            )
        )

    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                FmsFlowInstance.flow_number.ilike(pattern),
                FmsFlowInstance.title.ilike(pattern),
                FmsFlowInstance.reference_code.ilike(pattern),
                FmsFlowInstance.customer_or_vendor.ilike(pattern),
            )
        )
    if template_id is not None:
        stmt = stmt.where(FmsFlowInstance.template_id == template_id)
    if category is not None:
        stmt = stmt.where(
            FmsFlowInstance.template_id.in_(
                select(FmsFlowTemplate.id).where(FmsFlowTemplate.category == category.value)
            )
        )
    if branch_id is not None:
        stmt = stmt.where(FmsFlowInstance.branch_id == branch_id)
    if department_id is not None:
        stmt = stmt.where(FmsFlowInstance.department_id == department_id)
    if status is not None:
        stmt = stmt.where(FmsFlowInstance.status == status.value)

    return paginate_select(db, stmt, page, page_size)


def get_flow_instance(db: Session, actor: User, flow_id: uuid.UUID) -> FmsFlowInstance:
    flow = db.get(FmsFlowInstance, flow_id)
    if flow is None or flow.organization_id != actor.organization_id:
        raise NotFoundError("FMS flow instance not found.")
    _assert_flow_read_scope(actor, flow)
    return flow


def create_flow_instance(
    db: Session,
    actor: User,
    payload: FmsFlowInstanceCreate,
) -> FmsFlowInstance:
    if actor.role.code not in _MANAGER_ROLES:
        raise ForbiddenError("Only authorized managers can launch an FMS flow.")

    branch = db.get(Branch, payload.branch_id)
    if branch is None or branch.organization_id != actor.organization_id or not branch.is_active:
        raise BadRequestError("Target branch must exist and be active.")

    allowed = get_accessible_branch_ids(actor)
    if allowed is not None and payload.branch_id not in allowed:
        raise ForbiddenError("You do not have access to the selected branch.")

    if payload.department_id is not None:
        dept = db.get(Department, payload.department_id)
        if dept is None or dept.organization_id != actor.organization_id or not dept.is_active:
            raise BadRequestError("Selected department must exist and be active.")
        if (
            actor.role.code == RoleCode.DEPARTMENT_MANAGER.value
            and actor.employee is not None
            and payload.department_id != actor.employee.department_id
        ):
            raise ForbiddenError("Department Managers can only start flows in their department.")

    tmpl = get_flow_template(db, actor, payload.template_id)
    if not tmpl.is_active:
        raise BadRequestError("Cannot start a flow from an inactive template.")
    if tmpl.branch_id is not None and tmpl.branch_id != payload.branch_id:
        raise BadRequestError("Selected template is scoped to a different branch.")
    if not tmpl.stages:
        raise BadRequestError("FMS template must define at least one stage.")

    # Validate any stage-level employee assignments upfront
    validated_emp_ids: dict[int, uuid.UUID | None] = {}
    for step_num, emp_id in payload.stage_assignments.items():
        if emp_id is None:
            validated_emp_ids[step_num] = None
            continue
        emp = db.get(Employee, emp_id)
        if emp is None or emp.organization_id != actor.organization_id or not emp.is_active:
            raise BadRequestError("Assigned stage employee must exist and be active.")
        if emp.branch_id != payload.branch_id:
            raise BadRequestError("Assigned stage employee must belong to the flow's branch.")
        validated_emp_ids[step_num] = emp.id

    now = datetime.now(timezone.utc)
    flow = FmsFlowInstance(
        organization_id=actor.organization_id,
        flow_number=_generate_flow_number(),
        template_id=tmpl.id,
        title=payload.title,
        reference_code=payload.reference_code,
        customer_or_vendor=payload.customer_or_vendor,
        notes=payload.notes,
        priority=payload.priority.value,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        current_stage_order=1,
        status=FmsFlowStatus.IN_PROGRESS.value,
        started_at=now,
        created_by_user_id=actor.id,
    )
    db.add(flow)
    db.flush()

    for idx, st_tmpl in enumerate(sorted(tmpl.stages, key=lambda s: s.step_order), start=1):
        is_first = idx == 1
        db.add(
            FmsStageInstance(
                flow_instance_id=flow.id,
                stage_template_id=st_tmpl.id,
                step_order=idx,
                name=st_tmpl.name,
                description=st_tmpl.description,
                owner_role_code=st_tmpl.owner_role_code,
                department_id=st_tmpl.department_id or payload.department_id,
                assigned_employee_id=validated_emp_ids.get(idx),
                sla_hours=st_tmpl.sla_hours,
                due_at=(now + timedelta(hours=st_tmpl.sla_hours)) if is_first else None,
                status=(
                    FmsStageStatus.IN_PROGRESS.value
                    if is_first
                    else FmsStageStatus.PENDING.value
                ),
                requires_evidence=st_tmpl.requires_evidence,
                form_schema_json=list(st_tmpl.form_fields_json or []),
                form_data_json={},
                started_at=now if is_first else None,
            )
        )

    audit_service.record_audit(
        db,
        event_type="fms_flow.started",
        entity_type="fms_flow",
        entity_id=flow.id,
        actor=actor,
        branch_id=flow.branch_id,
        department_id=flow.department_id,
        description=f"Started FMS flow {flow.flow_number} ({flow.title}) from {tmpl.code}",
        changes={
            "after": {
                "flow_number": flow.flow_number,
                "template_code": tmpl.code,
                "title": flow.title,
                "reference_code": flow.reference_code,
                "stage_count": len(tmpl.stages),
            }
        },
    )
    first_stage_uid = notification_service.resolve_user_id_for_employee(
        db, validated_emp_ids.get(1)
    )
    if first_stage_uid is not None and first_stage_uid != actor.id:
        notification_service.notify_user(
            db,
            recipient_user_id=first_stage_uid,
            notification_type=NotificationType.FMS_STAGE_ASSIGNED,
            category=NotificationCategory.FMS,
            title=f"FMS Stage #1 Assigned: {flow.title}",
            message=f"Flow {flow.flow_number} started. Stage #1 is assigned to you.",
            entity_type="fms_flow",
            entity_id=flow.id,
            email_template_key="fms_stage_assigned",
        )
    db.commit()
    db.refresh(flow)
    return flow


def assign_stage_employee(
    db: Session,
    actor: User,
    flow_id: uuid.UUID,
    stage_id: uuid.UUID,
    payload: FmsStageAssignPayload,
) -> FmsFlowInstance:
    flow = get_flow_instance(db, actor, flow_id)
    _assert_flow_manage_scope(actor, flow)
    stage = next((s for s in flow.stages if s.id == stage_id), None)
    if stage is None:
        raise NotFoundError("FMS stage not found on this flow.")

    prev_emp_id = stage.assigned_employee_id
    if payload.assigned_employee_id is not None:
        emp = db.get(Employee, payload.assigned_employee_id)
        if emp is None or emp.organization_id != actor.organization_id or not emp.is_active:
            raise BadRequestError("Selected employee must exist and be active.")
        if emp.branch_id != flow.branch_id:
            raise BadRequestError("Employee must belong to the flow's branch.")
    stage.assigned_employee_id = payload.assigned_employee_id

    audit_service.record_audit(
        db,
        event_type="fms_stage.assigned",
        entity_type="fms_flow",
        entity_id=flow.id,
        actor=actor,
        branch_id=flow.branch_id,
        department_id=stage.department_id or flow.department_id,
        description=f"Updated assignee on stage #{stage.step_order} ({stage.name}) of {flow.flow_number}",
        changes={
            "stage_id": str(stage.id),
            "before": {"assigned_employee_id": str(prev_emp_id) if prev_emp_id else None},
            "after": {
                "assigned_employee_id": (
                    str(payload.assigned_employee_id) if payload.assigned_employee_id else None
                )
            },
        },
    )
    rec_uid = notification_service.resolve_user_id_for_employee(db, payload.assigned_employee_id)
    if rec_uid is not None and rec_uid != actor.id:
        notification_service.notify_user(
            db,
            recipient_user_id=rec_uid,
            notification_type=NotificationType.FMS_STAGE_ASSIGNED,
            category=NotificationCategory.FMS,
            title=f"FMS Stage Assigned: {flow.flow_number} (#{stage.step_order})",
            message=f"Stage '{stage.name}' on {flow.title} has been assigned to you.",
            entity_type="fms_flow",
            entity_id=flow.id,
            email_template_key="fms_stage_assigned",
        )
    db.commit()
    db.refresh(flow)
    return flow


def _validate_stage_form_submission(
    stage: FmsStageInstance,
    form_data: dict[str, object],
) -> dict[str, object]:
    """Validate submitted stage form values against the stage's immutable form_schema_json."""
    normalized: dict[str, object] = {}
    schema_fields = stage.form_schema_json or []
    schema_by_key = {str(f["key"]): f for f in schema_fields if isinstance(f, dict) and "key" in f}

    for key, raw_val in form_data.items():
        if key not in schema_by_key:
            normalized[str(key)] = raw_val

    for key, field_def in schema_by_key.items():
        label = str(field_def.get("label") or key)
        ftype = str(field_def.get("field_type") or FmsFormFieldType.TEXT.value)
        required = bool(field_def.get("required", False))
        val = form_data.get(key)

        if ftype == FmsFormFieldType.CHECKBOX.value:
            checked = bool(val)
            if required and not checked:
                raise BadRequestError(f"Form field '{label}' must be checked before completing this stage.")
            normalized[key] = checked
            continue

        if ftype == FmsFormFieldType.FILE.value:
            if required and not val and not stage.attachments:
                raise BadRequestError(
                    f"Form field '{label}' requires an uploaded evidence attachment."
                )
            if val is not None:
                normalized[key] = str(val)
            continue

        is_empty = val is None or (isinstance(val, str) and not val.strip())
        if is_empty:
            if required:
                raise BadRequestError(f"Form field '{label}' is required.")
            continue

        if ftype == FmsFormFieldType.NUMBER.value:
            try:
                normalized[key] = float(val)  # type: ignore[arg-type]
            except (TypeError, ValueError) as exc:
                raise BadRequestError(f"Form field '{label}' must be a valid number.") from exc
        elif ftype == FmsFormFieldType.DATE.value:
            try:
                date.fromisoformat(str(val).strip())
                normalized[key] = str(val).strip()
            except ValueError as exc:
                raise BadRequestError(f"Form field '{label}' must be an ISO date (YYYY-MM-DD).") from exc
        elif ftype == FmsFormFieldType.DROPDOWN.value:
            str_val = str(val).strip()
            options = [str(o) for o in (field_def.get("options") or [])]
            if options and str_val not in options:
                raise BadRequestError(f"Invalid selection '{str_val}' for field '{label}'.")
            normalized[key] = str_val
        else:
            normalized[key] = str(val).strip()

    return normalized


def advance_stage(
    db: Session,
    actor: User,
    flow_id: uuid.UUID,
    stage_id: uuid.UUID,
    payload: FmsStageCompletePayload,
) -> FmsFlowInstance:
    flow = get_flow_instance(db, actor, flow_id)
    if flow.status != FmsFlowStatus.IN_PROGRESS.value:
        raise BadRequestError(f"Cannot update stages while flow is '{flow.status}'.")

    stage = next((s for s in flow.stages if s.id == stage_id), None)
    if stage is None:
        raise NotFoundError("FMS stage not found on this flow.")

    if stage.step_order != flow.current_stage_order:
        raise BadRequestError(
            f"Stages must be executed sequentially. Active stage is step #{flow.current_stage_order}."
        )
    if stage.status in (FmsStageStatus.COMPLETED.value, FmsStageStatus.SKIPPED.value):
        raise BadRequestError("This stage has already been finalized.")

    if payload.action == "skip":
        _assert_flow_manage_scope(actor, flow)
    else:
        _assert_stage_actor(actor, flow, stage)
        validated_data = _validate_stage_form_submission(stage, payload.form_data)
        if stage.requires_evidence and not stage.attachments:
            raise BadRequestError(
                f"Stage '{stage.name}' requires at least one uploaded evidence attachment before completion."
            )
        stage.form_data_json = validated_data

    now = datetime.now(timezone.utc)
    stage.status = (
        FmsStageStatus.SKIPPED.value
        if payload.action == "skip"
        else FmsStageStatus.COMPLETED.value
    )
    stage.handoff_notes = payload.handoff_notes
    stage.completed_at = now
    stage.completed_by_user_id = actor.id

    next_stage = next((s for s in flow.stages if s.step_order > stage.step_order), None)
    if next_stage is not None:
        next_stage.status = FmsStageStatus.IN_PROGRESS.value
        next_stage.started_at = now
        next_stage.due_at = now + timedelta(hours=next_stage.sla_hours)
        flow.current_stage_order = next_stage.step_order
    else:
        flow.current_stage_order = None
        flow.status = FmsFlowStatus.COMPLETED.value
        flow.completed_at = now

    event_name = "fms_stage.skipped" if payload.action == "skip" else "fms_stage.completed"
    audit_service.record_audit(
        db,
        event_type=event_name,
        entity_type="fms_flow",
        entity_id=flow.id,
        actor=actor,
        branch_id=flow.branch_id,
        department_id=stage.department_id or flow.department_id,
        description=(
            f"{'Skipped' if payload.action == 'skip' else 'Completed'} stage #{stage.step_order} "
            f"({stage.name}) on {flow.flow_number}"
        ),
        changes={
            "stage_id": str(stage.id),
            "step_order": stage.step_order,
            "handoff_notes": payload.handoff_notes,
            "form_data": stage.form_data_json,
            "flow_status": flow.status,
            "next_stage_order": flow.current_stage_order,
        },
    )
    if next_stage is not None:
        next_uid = notification_service.resolve_user_id_for_employee(
            db, next_stage.assigned_employee_id
        )
        if next_uid is not None and next_uid != actor.id:
            notification_service.notify_user(
                db,
                recipient_user_id=next_uid,
                notification_type=NotificationType.FMS_STAGE_ASSIGNED,
                category=NotificationCategory.FMS,
                title=f"FMS Handoff Ready: {flow.flow_number} (#{next_stage.step_order})",
                message=f"{actor.full_name} completed stage #{stage.step_order} ('{stage.name}'). Stage '{next_stage.name}' is now active.",
                entity_type="fms_flow",
                entity_id=flow.id,
                email_template_key="fms_stage_assigned",
            )
    elif flow.created_by_user_id is not None and flow.created_by_user_id != actor.id:
        notification_service.notify_user(
            db,
            recipient_user_id=flow.created_by_user_id,
            notification_type=NotificationType.FMS_STAGE_COMPLETED,
            category=NotificationCategory.FMS,
            title=f"FMS Flow Completed: {flow.flow_number}",
            message=f"All stages completed for '{flow.title}'.",
            entity_type="fms_flow",
            entity_id=flow.id,
        )
    db.commit()
    db.refresh(flow)
    return flow


def update_flow_status(
    db: Session,
    actor: User,
    flow_id: uuid.UUID,
    payload: FmsFlowStatusUpdate,
) -> FmsFlowInstance:
    flow = get_flow_instance(db, actor, flow_id)
    _assert_flow_manage_scope(actor, flow)
    prev_status = flow.status
    if payload.status == FmsFlowStatus.COMPLETED:
        raise BadRequestError("Complete all stages sequentially rather than forcing completion status.")
    flow.status = payload.status.value
    if payload.notes:
        flow.notes = payload.notes

    audit_service.record_audit(
        db,
        event_type="fms_flow.status_changed",
        entity_type="fms_flow",
        entity_id=flow.id,
        actor=actor,
        branch_id=flow.branch_id,
        department_id=flow.department_id,
        description=f"Changed flow {flow.flow_number} status from {prev_status} to {flow.status}",
        changes={
            "before": {"status": prev_status},
            "after": {"status": flow.status, "notes": payload.notes},
        },
    )
    db.commit()
    db.refresh(flow)
    return flow


# --- FMS Stage Evidence Attachments ---


async def upload_stage_attachment(
    db: Session,
    actor: User,
    settings: Settings,
    flow_id: uuid.UUID,
    stage_id: uuid.UUID,
    file: UploadFile,
) -> FmsStageAttachment:
    flow = get_flow_instance(db, actor, flow_id)
    if flow.status in (FmsFlowStatus.COMPLETED.value, FmsFlowStatus.CANCELLED.value):
        raise BadRequestError(f"Cannot upload evidence while flow is '{flow.status}'.")

    stage = next((s for s in flow.stages if s.id == stage_id), None)
    if stage is None:
        raise NotFoundError("FMS stage not found on this flow.")
    _assert_stage_actor(actor, flow, stage)

    raw_filename = Path(file.filename or "evidence").name
    ext = Path(raw_filename).suffix.lower()
    if ext not in _ALLOWED_EXTENSIONS:
        raise BadRequestError(
            "Invalid file extension. Allowed extensions: .jpg, .jpeg, .png, .webp, .pdf."
        )

    data = await file.read()
    if not data:
        raise BadRequestError("Uploaded file cannot be empty.")
    if len(data) > settings.max_upload_size_bytes:
        max_mb = round(settings.max_upload_size_bytes / (1024 * 1024), 1)
        raise BadRequestError(f"File exceeds maximum allowed size of {max_mb} MB.")

    verified_ext, verified_mime = _detect_verified_format(data)
    ext_matches = (verified_ext == ".jpg" and ext in (".jpg", ".jpeg")) or (verified_ext == ext)
    if not ext_matches:
        raise BadRequestError("File extension does not match actual file content.")

    stored_filename = f"{uuid.uuid4().hex}{verified_ext}"
    storage_key = f"fms/{flow.id}/{stored_filename}"

    upload_root = _resolve_upload_root(settings)
    target_path = (upload_root / storage_key).resolve()
    if not target_path.is_relative_to(upload_root):
        raise BadRequestError("Invalid storage key path.")

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(data)

    attachment = FmsStageAttachment(
        flow_instance_id=flow.id,
        stage_instance_id=stage.id,
        original_filename=raw_filename[:255],
        stored_filename=stored_filename,
        storage_backend=settings.storage_backend,
        storage_key=storage_key,
        content_type=verified_mime,
        file_size_bytes=len(data),
        uploaded_by_user_id=actor.id,
    )
    db.add(attachment)
    db.flush()

    audit_service.record_audit(
        db,
        event_type="fms_evidence.uploaded",
        entity_type="fms_attachment",
        entity_id=attachment.id,
        actor=actor,
        branch_id=flow.branch_id,
        department_id=stage.department_id or flow.department_id,
        description=(
            f"Uploaded FMS evidence '{attachment.original_filename}' "
            f"for {flow.flow_number} stage #{stage.step_order}"
        ),
        changes={
            "flow_id": str(flow.id),
            "stage_id": str(stage.id),
            "content_type": verified_mime,
            "file_size_bytes": len(data),
        },
    )
    db.commit()
    db.refresh(attachment)
    return attachment


def get_fms_attachment_for_download(
    db: Session,
    actor: User,
    settings: Settings,
    attachment_id: uuid.UUID,
) -> tuple[FmsStageAttachment, Path]:
    attachment = db.get(FmsStageAttachment, attachment_id)
    if attachment is None:
        raise NotFoundError("FMS attachment not found.")
    flow = db.get(FmsFlowInstance, attachment.flow_instance_id)
    if flow is None:
        raise NotFoundError("Parent FMS flow not found.")
    _assert_flow_read_scope(actor, flow)

    upload_root = _resolve_upload_root(settings)
    file_path = (upload_root / attachment.storage_key).resolve()
    if not file_path.is_relative_to(upload_root) or not file_path.is_file():
        raise NotFoundError("Stored attachment file is unavailable.")

    audit_service.record_audit(
        db,
        event_type="fms_evidence.downloaded",
        entity_type="fms_attachment",
        entity_id=attachment.id,
        actor=actor,
        branch_id=flow.branch_id,
        department_id=flow.department_id,
        description=f"Accessed FMS evidence '{attachment.original_filename}' for {flow.flow_number}",
    )
    db.commit()
    return attachment, file_path
