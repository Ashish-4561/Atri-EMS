from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.organization import (
    EmployeeCreate,
    EmployeeCreateAccountRequest,
    EmployeeOut,
    EmployeeUpdate,
)
from app.services import organization_service, user_service

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.get("", response_model=PaginatedResponse[EmployeeOut])
def list_employees(
    search: str | None = Query(default=None, max_length=100),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    designation_id: uuid.UUID | None = Query(default=None),
    has_user_account: bool | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[EmployeeOut]:
    items, total, total_pages = organization_service.list_employees(
        db,
        current_user,
        search=search,
        branch_id=branch_id,
        department_id=department_id,
        designation_id=designation_id,
        has_user_account=has_user_account,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[EmployeeOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{employee_id}", response_model=EmployeeOut)
def get_employee(
    employee_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    employee = organization_service.get_employee(db, current_user, employee_id)
    return EmployeeOut.model_validate(employee)


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    current_user: User = Depends(
        require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.BRANCH_MANAGER)
    ),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    employee = organization_service.create_employee(db, current_user, payload)
    return EmployeeOut.model_validate(employee)


@router.patch("/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: uuid.UUID,
    payload: EmployeeUpdate,
    current_user: User = Depends(
        require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN, RoleCode.BRANCH_MANAGER)
    ),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    employee = organization_service.update_employee(db, current_user, employee_id, payload)
    return EmployeeOut.model_validate(employee)


@router.post("/{employee_id}/create-account", response_model=EmployeeOut)
def create_employee_login_account(
    employee_id: uuid.UUID,
    payload: EmployeeCreateAccountRequest,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    employee = user_service.create_account_for_employee(db, current_user, employee_id, payload)
    return EmployeeOut.model_validate(employee)
