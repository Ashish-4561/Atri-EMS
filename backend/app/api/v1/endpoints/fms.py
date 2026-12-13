from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.fms import FmsFlowCategory, FmsFlowStatus
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.fms import (
    FmsFlowInstanceCreate,
    FmsFlowInstanceOut,
    FmsFlowStatusUpdate,
    FmsFlowTemplateCreate,
    FmsFlowTemplateOut,
    FmsFlowTemplateUpdate,
    FmsStageAssignPayload,
    FmsStageAttachmentOut,
    FmsStageCompletePayload,
)
from app.services import fms_service

router = APIRouter(prefix="/fms", tags=["FMS (Flow Management System)"])

_TEMPLATE_MANAGER_ROLES = (
    RoleCode.SUPER_ADMIN,
    RoleCode.ADMIN,
    RoleCode.BRANCH_MANAGER,
)

_FLOW_MANAGER_ROLES = (
    RoleCode.SUPER_ADMIN,
    RoleCode.ADMIN,
    RoleCode.BRANCH_MANAGER,
    RoleCode.DEPARTMENT_MANAGER,
)


# --- Templates ---


@router.get("/templates", response_model=PaginatedResponse[FmsFlowTemplateOut])
def list_templates(
    search: str | None = Query(default=None, max_length=150),
    category: FmsFlowCategory | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FmsFlowTemplateOut]:
    items, total, total_pages = fms_service.list_flow_templates(
        db,
        current_user,
        search=search,
        category=category,
        branch_id=branch_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[FmsFlowTemplateOut.model_validate(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/templates/{template_id}", response_model=FmsFlowTemplateOut)
def get_template(
    template_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FmsFlowTemplateOut:
    tmpl = fms_service.get_flow_template(db, current_user, template_id)
    return FmsFlowTemplateOut.model_validate(tmpl)


@router.post("/templates", response_model=FmsFlowTemplateOut, status_code=status.HTTP_201_CREATED)
def create_template(
    payload: FmsFlowTemplateCreate,
    current_user: User = Depends(require_roles(*_TEMPLATE_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> FmsFlowTemplateOut:
    tmpl = fms_service.create_flow_template(db, current_user, payload)
    return FmsFlowTemplateOut.model_validate(tmpl)


@router.patch("/templates/{template_id}", response_model=FmsFlowTemplateOut)
def update_template(
    template_id: uuid.UUID,
    payload: FmsFlowTemplateUpdate,
    current_user: User = Depends(require_roles(*_TEMPLATE_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> FmsFlowTemplateOut:
    tmpl = fms_service.update_flow_template(db, current_user, template_id, payload)
    return FmsFlowTemplateOut.model_validate(tmpl)


# --- Flow Instances & Sequential Stages ---


@router.get("/flows", response_model=PaginatedResponse[FmsFlowInstanceOut])
def list_flows(
    search: str | None = Query(default=None, max_length=150),
    template_id: uuid.UUID | None = Query(default=None),
    category: FmsFlowCategory | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    status_filter: FmsFlowStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FmsFlowInstanceOut]:
    items, total, total_pages = fms_service.list_flow_instances(
        db,
        current_user,
        search=search,
        template_id=template_id,
        category=category,
        branch_id=branch_id,
        department_id=department_id,
        status=status_filter,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[FmsFlowInstanceOut.model_validate(f) for f in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/flows/{flow_id}", response_model=FmsFlowInstanceOut)
def get_flow(
    flow_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FmsFlowInstanceOut:
    flow = fms_service.get_flow_instance(db, current_user, flow_id)
    return FmsFlowInstanceOut.model_validate(flow)


@router.post("/flows", response_model=FmsFlowInstanceOut, status_code=status.HTTP_201_CREATED)
def create_flow(
    payload: FmsFlowInstanceCreate,
    current_user: User = Depends(require_roles(*_FLOW_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> FmsFlowInstanceOut:
    flow = fms_service.create_flow_instance(db, current_user, payload)
    return FmsFlowInstanceOut.model_validate(flow)


@router.patch("/flows/{flow_id}/status", response_model=FmsFlowInstanceOut)
def update_flow_status(
    flow_id: uuid.UUID,
    payload: FmsFlowStatusUpdate,
    current_user: User = Depends(require_roles(*_FLOW_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> FmsFlowInstanceOut:
    flow = fms_service.update_flow_status(db, current_user, flow_id, payload)
    return FmsFlowInstanceOut.model_validate(flow)


@router.patch("/flows/{flow_id}/stages/{stage_id}/assign", response_model=FmsFlowInstanceOut)
def assign_stage(
    flow_id: uuid.UUID,
    stage_id: uuid.UUID,
    payload: FmsStageAssignPayload,
    current_user: User = Depends(require_roles(*_FLOW_MANAGER_ROLES)),
    db: Session = Depends(get_db),
) -> FmsFlowInstanceOut:
    flow = fms_service.assign_stage_employee(db, current_user, flow_id, stage_id, payload)
    return FmsFlowInstanceOut.model_validate(flow)


@router.post("/flows/{flow_id}/stages/{stage_id}/advance", response_model=FmsFlowInstanceOut)
def advance_stage(
    flow_id: uuid.UUID,
    stage_id: uuid.UUID,
    payload: FmsStageCompletePayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FmsFlowInstanceOut:
    flow = fms_service.advance_stage(db, current_user, flow_id, stage_id, payload)
    return FmsFlowInstanceOut.model_validate(flow)


# --- Stage Evidence Attachments ---


@router.post(
    "/flows/{flow_id}/stages/{stage_id}/attachments",
    response_model=FmsStageAttachmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_stage_attachment(
    flow_id: uuid.UUID,
    stage_id: uuid.UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FmsStageAttachmentOut:
    attachment = await fms_service.upload_stage_attachment(
        db, current_user, settings, flow_id, stage_id, file
    )
    return FmsStageAttachmentOut.model_validate(attachment)


@router.get("/attachments/{attachment_id}/download")
def download_stage_attachment(
    attachment_id: uuid.UUID,
    download: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    attachment, file_path = fms_service.get_fms_attachment_for_download(
        db, current_user, settings, attachment_id
    )
    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=file_path,
        media_type=attachment.content_type,
        filename=attachment.original_filename,
        content_disposition_type=disposition,
    )
