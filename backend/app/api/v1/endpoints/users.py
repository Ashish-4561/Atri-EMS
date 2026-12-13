from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.common import PaginatedResponse
from app.schemas.organization import (
    UserCreate,
    UserManageOut,
    UserResetPasswordRequest,
    UserUpdate,
)
from app.services import user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=PaginatedResponse[UserManageOut])
def list_users(
    search: str | None = Query(default=None, max_length=100),
    role_code: RoleCode | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserManageOut]:
    items, total, total_pages = user_service.list_users(
        db,
        current_user,
        search=search,
        role_code=role_code,
        branch_id=branch_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[user_service.serialize_user_manage(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{user_id}", response_model=UserManageOut)
def get_user(
    user_id: uuid.UUID,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> UserManageOut:
    user = user_service.get_user(db, current_user, user_id)
    return user_service.serialize_user_manage(user)


@router.post("", response_model=UserManageOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> UserManageOut:
    user = user_service.create_user(db, current_user, payload)
    return user_service.serialize_user_manage(user)


@router.patch("/{user_id}", response_model=UserManageOut)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> UserManageOut:
    user = user_service.update_user(db, current_user, user_id, payload)
    return user_service.serialize_user_manage(user)


@router.post("/{user_id}/reset-password", response_model=MessageResponse)
def reset_user_password(
    user_id: uuid.UUID,
    payload: UserResetPasswordRequest,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> MessageResponse:
    user_service.reset_user_password(db, current_user, user_id, payload.new_password)
    return MessageResponse(message="User password reset successfully.")
