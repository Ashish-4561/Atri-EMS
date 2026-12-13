from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.organization import DesignationCreate, DesignationOut, DesignationUpdate
from app.services import organization_service

router = APIRouter(prefix="/designations", tags=["Designations"])


@router.get("", response_model=PaginatedResponse[DesignationOut])
def list_designations(
    search: str | None = Query(default=None, max_length=100),
    department_id: uuid.UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DesignationOut]:
    items, total, total_pages = organization_service.list_designations(
        db,
        current_user,
        search=search,
        department_id=department_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[DesignationOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{designation_id}", response_model=DesignationOut)
def get_designation(
    designation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DesignationOut:
    designation = organization_service.get_designation(db, current_user, designation_id)
    return DesignationOut.model_validate(designation)


@router.post("", response_model=DesignationOut, status_code=status.HTTP_201_CREATED)
def create_designation(
    payload: DesignationCreate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> DesignationOut:
    designation = organization_service.create_designation(db, payload, actor=current_user)
    return DesignationOut.model_validate(designation)


@router.patch("/{designation_id}", response_model=DesignationOut)
def update_designation(
    designation_id: uuid.UUID,
    payload: DesignationUpdate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> DesignationOut:
    designation = organization_service.update_designation(db, designation_id, payload, actor=current_user)
    return DesignationOut.model_validate(designation)
