from __future__ import annotations

from pathlib import Path
import uuid

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.attachment import TaskSubmissionAttachment
from app.models.task import Task, TaskStatus, TaskSubmission
from app.models.user import User
from app.services import audit_service
from app.services.errors import BadRequestError, ForbiddenError, NotFoundError
from app.services.task_execution_service import _assert_execution_actor
from app.services.task_service import _assert_read_scope, get_task

_ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}


def _detect_verified_format(data: bytes) -> tuple[str, str]:
    """Verify actual binary magic header rather than trusting file extension or client MIME."""
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp", "image/webp"
    if data.startswith(b"%PDF-"):
        return ".pdf", "application/pdf"
    raise BadRequestError(
        "Unsupported or corrupted file content. Allowed formats: JPG, JPEG, PNG, WEBP, and PDF."
    )


def _resolve_upload_root(settings: Settings) -> Path:
    root = Path(settings.upload_dir)
    if not root.is_absolute():
        backend_root = Path(__file__).resolve().parents[2]
        root = (backend_root / root).resolve()
    else:
        root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


async def upload_task_attachment(
    db: Session,
    actor: User,
    settings: Settings,
    task_id: uuid.UUID,
    file: UploadFile,
    submission_id: uuid.UUID | None = None,
) -> TaskSubmissionAttachment:
    task = get_task(db, actor, task_id)
    _assert_execution_actor(actor, task)

    if task.status in (TaskStatus.APPROVED.value, TaskStatus.CANCELLED.value):
        raise BadRequestError(f"Cannot upload evidence to a task that is '{task.status}'.")

    if submission_id is not None:
        submission = db.get(TaskSubmission, submission_id)
        if submission is None or submission.task_id != task.id:
            raise NotFoundError("Task submission not found for this task.")

    raw_filename = Path(file.filename or "evidence").name
    ext = Path(raw_filename).suffix.lower()
    if ext not in _ALLOWED_EXTENSIONS:
        raise BadRequestError(
            "Invalid file extension. Allowed extensions: .jpg, .jpeg, .png, .webp, .pdf."
        )

    data = await file.read()
    if not data:
        raise BadRequestError("Uploaded file cannot be empty.")
    if len(data) > settings.max_upload_size_bytes:
        max_mb = round(settings.max_upload_size_bytes / (1024 * 1024), 1)
        raise BadRequestError(f"File exceeds maximum allowed size of {max_mb} MB.")

    verified_ext, verified_mime = _detect_verified_format(data)
    ext_matches = (
        (verified_ext == ".jpg" and ext in (".jpg", ".jpeg"))
        or (verified_ext == ext)
    )
    if not ext_matches:
        raise BadRequestError("File extension does not match actual file content.")

    stored_filename = f"{uuid.uuid4().hex}{verified_ext}"
    storage_key = f"{task.id}/{stored_filename}"

    upload_root = _resolve_upload_root(settings)
    target_path = (upload_root / storage_key).resolve()
    if not target_path.is_relative_to(upload_root):
        raise BadRequestError("Invalid storage key path.")

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(data)

    attachment = TaskSubmissionAttachment(
        task_id=task.id,
        submission_id=submission_id,
        original_filename=raw_filename[:255],
        stored_filename=stored_filename,
        storage_backend=settings.storage_backend,
        storage_key=storage_key,
        content_type=verified_mime,
        file_size_bytes=len(data),
        uploaded_by_user_id=actor.id,
    )
    db.add(attachment)
    db.flush()

    audit_service.record_audit(
        db,
        event_type="evidence.uploaded",
        entity_type="task_attachment",
        entity_id=attachment.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Uploaded evidence '{attachment.original_filename}' ({verified_mime}, {len(data)} bytes) for {task.task_code}.",
        changes={
            "task_id": str(task.id),
            "submission_id": str(submission_id) if submission_id else None,
            "content_type": verified_mime,
            "file_size_bytes": len(data),
        },
    )

    db.commit()
    db.refresh(attachment)
    return attachment


def list_task_attachments(
    db: Session,
    actor: User,
    task_id: uuid.UUID,
) -> list[TaskSubmissionAttachment]:
    task = get_task(db, actor, task_id)
    return list(
        db.scalars(
            select(TaskSubmissionAttachment)
            .where(TaskSubmissionAttachment.task_id == task.id)
            .order_by(TaskSubmissionAttachment.created_at.desc())
        )
        .unique()
        .all()
    )


def get_attachment_for_download(
    db: Session,
    actor: User,
    settings: Settings,
    attachment_id: uuid.UUID,
) -> tuple[TaskSubmissionAttachment, Path]:
    attachment = db.get(TaskSubmissionAttachment, attachment_id)
    if attachment is None:
        raise NotFoundError("Attachment not found.")

    task = db.get(Task, attachment.task_id)
    if task is None or task.organization_id != actor.organization_id:
        raise NotFoundError("Parent task not found.")

    _assert_read_scope(actor, task)

    upload_root = _resolve_upload_root(settings)
    file_path = (upload_root / attachment.storage_key).resolve()
    if not file_path.is_relative_to(upload_root) or not file_path.is_file():
        raise NotFoundError("Stored attachment file is unavailable.")

    audit_service.record_audit(
        db,
        event_type="evidence.downloaded",
        entity_type="task_attachment",
        entity_id=attachment.id,
        actor=actor,
        branch_id=task.branch_id,
        department_id=task.department_id,
        description=f"Accessed evidence '{attachment.original_filename}' for {task.task_code}.",
    )
    db.commit()
    return attachment, file_path
