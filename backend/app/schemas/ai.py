from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field


class AiQueryIntent(str, Enum):
    DAILY_OPERATIONAL_SUMMARY = "daily_operational_summary"
    WEEKLY_PERFORMANCE_SUMMARY = "weekly_performance_summary"
    MONTHLY_MANAGEMENT_SUMMARY = "monthly_management_summary"
    PENDING_TASKS_TODAY = "pending_tasks_today"
    OVERDUE_BOTTLENECKS = "overdue_bottlenecks"
    EMPLOYEE_ASSIGNMENTS = "employee_assignments"
    BRANCH_PERFORMANCE = "branch_performance"
    DEPARTMENT_WORKLOAD = "department_workload"
    FMS_WORKFLOWS = "fms_workflows"
    VERIFICATION_SUMMARY = "verification_summary"


class AiPromptSuggestionOut(BaseModel):
    intent: AiQueryIntent
    label: str
    prompt: str
    category: str


class AiAvailabilityOut(BaseModel):
    ai_enabled: bool
    chat_available: bool
    status_message: str


class AiAdminStatusOut(BaseModel):
    ai_enabled: bool
    ollama_reachable: bool
    ollama_base_url: str
    configured_model: str
    model_available: bool
    installed_models: list[str]
    timeout_seconds: float
    status_message: str
    checked_at: datetime


class AiConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=180)


class AiMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    intent_key: str | None = None
    model_name: str | None = None
    context_summary: dict[str, Any] | None = None
    created_at: datetime


class AiConversationSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
    last_message_preview: str | None = None


class AiConversationDetailOut(BaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[AiMessageOut]


class AiChatRequest(BaseModel):
    conversation_id: uuid.UUID | None = None
    message: str = Field(min_length=1, max_length=2000)
    intent_hint: AiQueryIntent | None = None
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    employee_id: uuid.UUID | None = None


class AiChatResponse(BaseModel):
    conversation: AiConversationSummaryOut
    user_message: AiMessageOut
    assistant_message: AiMessageOut
    intent_used: AiQueryIntent
    scope_label: str
    data_snapshot: dict[str, Any]
