from __future__ import annotations

from datetime import date
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.task import SubmissionReviewStatus, TaskPriority
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.verification_audit import (
    VerificationHistoryItemOut,
    VerificationQueueItemOut,
)
from app.services import verification_service

router = APIRouter(prefix="/verifications", tags=["Verifications"])

_REVIEWER_ROLES = (
    RoleCode.SUPER_ADMIN,
    RoleCode.ADMIN,
    RoleCode.BRANCH_MANAGER,
    RoleCode.DEPARTMENT_MANAGER,
)


@router.get("/queue", response_model=PaginatedResponse[VerificationQueueItemOut])
def list_verification_queue(
    search: str | None = Query(default=None, max_length=150),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    employee_id: uuid.UUID | None = Query(default=None),
    priority: TaskPriority | None = Query(default=None),
    submitted_from: date | None = Query(default=None),
    submitted_to: date | None = Query(default=None),
    sort_by: str = Query(default="submitted_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles(*_REVIEWER_ROLES)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[VerificationQueueItemOut]:
    items, total, total_pages = verification_service.list_verification_queue(
        db,
        current_user,
        search=search,
        branch_id=branch_id,
        department_id=department_id,
        employee_id=employee_id,
        priority=priority,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/history", response_model=PaginatedResponse[VerificationHistoryItemOut])
def list_verification_history(
    search: str | None = Query(default=None, max_length=150),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    employee_id: uuid.UUID | None = Query(default=None),
    review_status: SubmissionReviewStatus | None = Query(default=None),
    submitted_from: date | None = Query(default=None),
    submitted_to: date | None = Query(default=None),
    sort_by: str = Query(default="submitted_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[VerificationHistoryItemOut]:
    items, total, total_pages = verification_service.list_verification_history(
        db,
        current_user,
        search=search,
        branch_id=branch_id,
        department_id=department_id,
        employee_id=employee_id,
        review_status=review_status,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
