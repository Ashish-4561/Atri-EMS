from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.organization import BranchCreate, BranchOut, BranchUpdate
from app.services import organization_service

router = APIRouter(prefix="/branches", tags=["Branches"])


@router.get("", response_model=PaginatedResponse[BranchOut])
def list_branches(
    search: str | None = Query(default=None, max_length=100),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[BranchOut]:
    items, total, total_pages = organization_service.list_branches(
        db,
        current_user,
        search=search,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[BranchOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{branch_id}", response_model=BranchOut)
def get_branch(
    branch_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BranchOut:
    branch = organization_service.get_branch(db, current_user, branch_id)
    return BranchOut.model_validate(branch)


@router.post("", response_model=BranchOut, status_code=status.HTTP_201_CREATED)
def create_branch(
    payload: BranchCreate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> BranchOut:
    branch = organization_service.create_branch(db, current_user, payload)
    return BranchOut.model_validate(branch)


@router.patch("/{branch_id}", response_model=BranchOut)
def update_branch(
    branch_id: uuid.UUID,
    payload: BranchUpdate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> BranchOut:
    branch = organization_service.update_branch(db, current_user, branch_id, payload)
    return BranchOut.model_validate(branch)
