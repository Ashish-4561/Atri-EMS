from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.automation import NotificationCategory
from app.models.user import User
from app.schemas.automation import (
    NotificationOut,
    NotificationPreferenceOut,
    NotificationPreferenceUpdate,
    NotificationUnreadCountOut,
)
from app.schemas.common import PaginatedResponse
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["Notifications & Preferences"])


@router.get("", response_model=PaginatedResponse[NotificationOut])
def list_notifications(
    category: NotificationCategory | None = Query(default=None),
    notification_type: str | None = Query(default=None, max_length=60),
    is_read: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[NotificationOut]:
    items, total, total_pages = notification_service.list_notifications(
        db,
        current_user,
        category=category,
        notification_type=notification_type,
        is_read=is_read,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(
        items=[NotificationOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/unread-count", response_model=NotificationUnreadCountOut)
def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationUnreadCountOut:
    return NotificationUnreadCountOut(
        unread_count=notification_service.get_unread_count(db, current_user)
    )


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationOut:
    notif = notification_service.mark_notification_read(db, current_user, notification_id)
    return NotificationOut.model_validate(notif)


@router.post("/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    updated = notification_service.mark_all_notifications_read(db, current_user)
    return {"updated_count": updated}


@router.get("/preferences", response_model=NotificationPreferenceOut)
def get_my_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationPreferenceOut:
    pref = notification_service.get_or_create_preferences(db, current_user.id)
    db.commit()
    return NotificationPreferenceOut.model_validate(pref)


@router.patch("/preferences", response_model=NotificationPreferenceOut)
def update_my_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationPreferenceOut:
    pref = notification_service.update_preferences(db, current_user, payload)
    return NotificationPreferenceOut.model_validate(pref)

