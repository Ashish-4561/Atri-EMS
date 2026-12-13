from __future__ import annotations

from datetime import date
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.checklist import ChecklistInstanceStatus
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.checklists import (
    ChecklistGenerateRequest,
    ChecklistInstanceItemToggle,
    ChecklistInstanceOut,
    ChecklistTemplateCreate,
    ChecklistTemplateItemCreate,
    ChecklistTemplateItemOut,
    ChecklistTemplateItemUpdate,
    ChecklistTemplateOut,
    ChecklistTemplateUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services import checklist_service

router = APIRouter(prefix="/checklists", tags=["Daily Checklists"])

_TEMPLATE_MANAGER_ROLES = (
    RoleCode.SUPER_ADMIN,
    RoleCode.ADMIN,
    RoleCode.BRANCH_MANAGER,
    RoleCode.DEPARTMENT_MANAGER,
)


@router.get("/templates", response_model=PaginatedResponse[ChecklistTemplateOut])
def list_templates(
    search: str | None = Query(default=None, max_length=150),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ChecklistTemplateOut]:
    items, total, total_pages = checklist_service.list_templates(
        db,
        current_user,
        search=search,
        branch_id=branch_id,
        department_id=department_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[ChecklistTemplateOut.model_validate(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post(
    "/templates",
    response_model=ChecklistTemplateOut,
    status_code=status.HTTP_201_CREATED,
)
def create_template(
    payload: ChecklistTemplateCreate,
    current_user: User = Depends(require_roles(*_TEMPLATE_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> ChecklistTemplateOut:
    template = checklist_service.create_template(db, current_user, payload)
    return ChecklistTemplateOut.model_validate(template)


@router.patch("/templates/{template_id}", response_model=ChecklistTemplateOut)
def update_template(
    template_id: uuid.UUID,
    payload: ChecklistTemplateUpdate,
    current_user: User = Depends(require_roles(*_TEMPLATE_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> ChecklistTemplateOut:
    template = checklist_service.update_template(db, current_user, template_id, payload)
    return ChecklistTemplateOut.model_validate(template)


@router.post(
    "/templates/{template_id}/items",
    response_model=ChecklistTemplateItemOut,
    status_code=status.HTTP_201_CREATED,
)
def add_template_item(
    template_id: uuid.UUID,
    payload: ChecklistTemplateItemCreate,
    current_user: User = Depends(require_roles(*_TEMPLATE_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> ChecklistTemplateItemOut:
    item = checklist_service.add_template_item(db, current_user, template_id, payload)
    return ChecklistTemplateItemOut.model_validate(item)


@router.patch("/templates/{template_id}/items/{item_id}", response_model=ChecklistTemplateItemOut)
def update_template_item(
    template_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ChecklistTemplateItemUpdate,
    current_user: User = Depends(require_roles(*_TEMPLATE_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> ChecklistTemplateItemOut:
    item = checklist_service.update_template_item(
        db, current_user, template_id, item_id, payload
    )
    return ChecklistTemplateItemOut.model_validate(item)


# --- Daily Checklist Instances ---


@router.get("/instances", response_model=PaginatedResponse[ChecklistInstanceOut])
def list_instances(
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    scheduled_date: date | None = Query(default=None),
    status_filter: ChecklistInstanceStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ChecklistInstanceOut]:
    items, total, total_pages = checklist_service.list_instances(
        db,
        current_user,
        branch_id=branch_id,
        department_id=department_id,
        scheduled_date=scheduled_date,
        status=status_filter,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[checklist_service.serialize_checklist_instance(inst) for inst in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/instances/{instance_id}", response_model=ChecklistInstanceOut)
def get_instance(
    instance_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChecklistInstanceOut:
    inst = checklist_service.get_instance(db, current_user, instance_id)
    return checklist_service.serialize_checklist_instance(inst)


@router.post(
    "/instances/generate",
    response_model=ChecklistInstanceOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_instance(
    payload: ChecklistGenerateRequest,
    current_user: User = Depends(require_roles(*_TEMPLATE_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> ChecklistInstanceOut:
    inst = checklist_service.generate_checklist_instance(db, current_user, payload)
    return checklist_service.serialize_checklist_instance(inst)


@router.patch(
    "/instances/{instance_id}/items/{item_id}",
    response_model=ChecklistInstanceOut,
)
def toggle_instance_item(
    instance_id: uuid.UUID,
    item_id: uuid.UUID,
    payload: ChecklistInstanceItemToggle,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChecklistInstanceOut:
    inst = checklist_service.toggle_instance_item(
        db, current_user, instance_id, item_id, payload
    )
    return checklist_service.serialize_checklist_instance(inst)
