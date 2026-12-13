from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.organization import DepartmentCreate, DepartmentOut, DepartmentUpdate
from app.services import organization_service

router = APIRouter(prefix="/departments", tags=["Departments"])


@router.get("", response_model=PaginatedResponse[DepartmentOut])
def list_departments(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DepartmentOut]:
    items, total, total_pages = organization_service.list_departments(
        db,
        current_user,
        search=search,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[DepartmentOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{department_id}", response_model=DepartmentOut)
def get_department(
    department_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    department = organization_service.get_department(db, current_user, department_id)
    return DepartmentOut.model_validate(department)


@router.post("", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    department = organization_service.create_department(db, payload, actor=current_user)
    return DepartmentOut.model_validate(department)


@router.patch("/{department_id}", response_model=DepartmentOut)
def update_department(
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> DepartmentOut:
    department = organization_service.update_department(db, department_id, payload, actor=current_user)
    return DepartmentOut.model_validate(department)
