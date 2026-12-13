from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.dashboard import ExecutionDashboardSummary
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/execution-summary", response_model=ExecutionDashboardSummary)
def get_execution_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExecutionDashboardSummary:
    """Return role-scoped task execution metrics, attention tasks, and activity timeline."""
    return dashboard_service.get_execution_dashboard_summary(db, current_user)
