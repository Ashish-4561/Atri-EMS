from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.role import Role, RoleCode
from app.models.user import User
from app.schemas.auth import RoleOut

router = APIRouter(prefix="/roles", tags=["Roles"])


@router.get("", response_model=list[RoleOut])
def list_roles(
    _: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    db: Session = Depends(get_db),
) -> list[RoleOut]:
    """List system roles ordered from highest to lowest privilege."""
    roles = db.scalars(select(Role).order_by(Role.hierarchy_level.desc())).all()
    return [RoleOut.model_validate(role) for role in roles]
