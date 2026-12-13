from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.tasks import TaskSessionCreate, TaskSessionOut, TaskSessionUpdate
from app.services import task_service

router = APIRouter(prefix="/sessions", tags=["Task Sessions"])


@router.get("", response_model=list[TaskSessionOut])
def list_sessions(
    is_active: bool | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskSessionOut]:
    sessions = task_service.list_sessions(db, current_user, is_active=is_active)
    return [TaskSessionOut.model_validate(s) for s in sessions]


@router.post("", response_model=TaskSessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: TaskSessionCreate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> TaskSessionOut:
    session_obj = task_service.create_session(db, payload, actor=current_user)
    return TaskSessionOut.model_validate(session_obj)


@router.patch("/{session_id}", response_model=TaskSessionOut)
def update_session(
    session_id: uuid.UUID,
    payload: TaskSessionUpdate,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> TaskSessionOut:
    session_obj = task_service.update_session(db, session_id, payload, actor=current_user)
    return TaskSessionOut.model_validate(session_obj)
