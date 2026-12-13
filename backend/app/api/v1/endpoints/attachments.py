from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.tasks import TaskAttachmentOut
from app.services import attachment_service

router = APIRouter(tags=["Evidence Attachments"])


@router.post(
    "/tasks/{task_id}/attachments",
    response_model=TaskAttachmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_task_attachment(
    task_id: uuid.UUID,
    file: UploadFile = File(...),
    submission_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TaskAttachmentOut:
    attachment = await attachment_service.upload_task_attachment(
        db,
        current_user,
        settings,
        task_id,
        file,
        submission_id=submission_id,
    )
    return TaskAttachmentOut.model_validate(attachment)


@router.get("/tasks/{task_id}/attachments", response_model=list[TaskAttachmentOut])
def list_task_attachments(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskAttachmentOut]:
    items = attachment_service.list_task_attachments(db, current_user, task_id)
    return [TaskAttachmentOut.model_validate(item) for item in items]


@router.get("/attachments/{attachment_id}/download")
def download_attachment(
    attachment_id: uuid.UUID,
    download: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    attachment, file_path = attachment_service.get_attachment_for_download(
        db, current_user, settings, attachment_id
    )
    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=file_path,
        media_type=attachment.content_type,
        filename=attachment.original_filename,
        content_disposition_type=disposition,
    )
