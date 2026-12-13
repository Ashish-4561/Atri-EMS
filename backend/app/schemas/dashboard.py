from __future__ import annotations

from datetime import datetime
import uuid

from pydantic import BaseModel

from app.schemas.tasks import TaskOut
from app.schemas.verification_audit import AuditLogOut, VerificationHistoryItemOut


class TaskExecutionCounts(BaseModel):
    total_active: int = 0
    pending: int = 0
    in_progress: int = 0
    submitted_for_verification: int = 0
    approved: int = 0
    rejected: int = 0
    overdue: int = 0
    delegated: int = 0


class DashboardActivityOut(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    task_code: str
    task_title: str
    activity_type: str
    description: str
    actor_name: str | None = None
    created_at: datetime


class ExecutionDashboardSummary(BaseModel):
    role_code: str
    is_employee_view: bool
    counts: TaskExecutionCounts
    attention_tasks: list[TaskOut]
    recently_updated_tasks: list[TaskOut]
    recent_activities: list[DashboardActivityOut]
    recent_verifications: list[VerificationHistoryItemOut] = []
    recent_audit_logs: list[AuditLogOut] = []
