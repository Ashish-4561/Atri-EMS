from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.ai import (
    AiAdminStatusOut,
    AiAvailabilityOut,
    AiChatRequest,
    AiChatResponse,
    AiConversationCreate,
    AiConversationDetailOut,
    AiConversationSummaryOut,
    AiPromptSuggestionOut,
)
from app.schemas.auth import MessageResponse
from app.services import ai_service

router = APIRouter(prefix="/ai", tags=["AI Assistant"])


@router.get("/availability", response_model=AiAvailabilityOut)
def ai_availability(
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> AiAvailabilityOut:
    _ = current_user
    return ai_service.get_ai_availability(settings)


@router.get("/prompts", response_model=list[AiPromptSuggestionOut])
def ai_prompt_suggestions(
    current_user: User = Depends(get_current_user),
) -> list[AiPromptSuggestionOut]:
    return ai_service.get_role_prompt_suggestions(current_user)


@router.get("/conversations", response_model=list[AiConversationSummaryOut])
def list_ai_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AiConversationSummaryOut]:
    return ai_service.list_conversations(db, current_user)


@router.post(
    "/conversations",
    response_model=AiConversationSummaryOut,
    status_code=status.HTTP_201_CREATED,
)
def create_ai_conversation(
    payload: AiConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AiConversationSummaryOut:
    return ai_service.create_conversation(db, current_user, title=payload.title)


@router.get("/conversations/{conversation_id}", response_model=AiConversationDetailOut)
def get_ai_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AiConversationDetailOut:
    return ai_service.get_conversation_detail(db, current_user, conversation_id)


@router.delete("/conversations/{conversation_id}", response_model=MessageResponse)
def delete_ai_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    ai_service.delete_conversation(db, current_user, conversation_id)
    return MessageResponse(message="Conversation deleted.")


@router.post("/chat", response_model=AiChatResponse)
def chat_with_ai(
    payload: AiChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AiChatResponse:
    return ai_service.send_chat_message(db, current_user, settings, payload)


@router.get("/admin/status", response_model=AiAdminStatusOut)
def get_ai_admin_status(
    _: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    settings: Settings = Depends(get_settings),
) -> AiAdminStatusOut:
    return ai_service.check_ollama_status(settings)


@router.post("/admin/test-connection", response_model=AiAdminStatusOut)
def test_ai_connection(
    _: User = Depends(require_roles(RoleCode.SUPER_ADMIN, RoleCode.ADMIN)),
    settings: Settings = Depends(get_settings),
) -> AiAdminStatusOut:
    return ai_service.check_ollama_status(settings)
