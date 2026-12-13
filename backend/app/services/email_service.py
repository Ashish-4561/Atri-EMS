from __future__ import annotations

from datetime import datetime, timezone
from email.message import EmailMessage
import smtplib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.automation import EmailDeliveryLog, NotificationPreference
from app.models.user import User


def is_smtp_configured(settings: Settings) -> bool:
    return bool(settings.smtp_host.strip() and settings.smtp_from_email.strip())


def render_email_template(
    template_key: str,
    *,
    recipient_name: str,
    title: str,
    message: str,
) -> tuple[str, str]:
    """Render clean plain-text subject & body without exposing internal secrets."""
    prefixes = {
        "task_assigned": "[Task Assigned]",
        "task_due_reminder": "[Deadline Reminder]",
        "task_approved": "[Task Approved]",
        "task_rejected": "[Action Required - Rejected]",
        "fms_stage_assigned": "[FMS Stage Assigned]",
        "escalation_alert": "[SLA Escalation Alert]",
    }
    tag = prefixes.get(template_key, "[Operations Alert]")
    subject = f"{tag} {title}"
    body = (
        f"Hello {recipient_name},\n\n"
        f"{message}\n\n"
        f"Please log in to your Atri EMS Workspace for details.\n"
        f"---\nAtri EMS – Employee Management System"
    )
    return subject[:250], body


def send_notification_email(
    db: Session,
    settings: Settings,
    *,
    recipient_user: User,
    template_key: str,
    title: str,
    message: str,
    dedupe_key: str | None = None,
    is_mandatory: bool = False,
) -> EmailDeliveryLog:
    """Optionally deliver email via SMTP without ever rolling back caller transactions."""
    if dedupe_key:
        existing = db.scalar(
            select(EmailDeliveryLog).where(EmailDeliveryLog.dedupe_key == dedupe_key)
        )
        if existing is not None:
            return existing

    subject, body = render_email_template(
        template_key,
        recipient_name=recipient_user.full_name,
        title=title,
        message=message,
    )

    pref = db.scalar(
        select(NotificationPreference).where(NotificationPreference.user_id == recipient_user.id)
    )
    if pref is not None and not pref.email_enabled and not is_mandatory:
        log = EmailDeliveryLog(
            organization_id=recipient_user.organization_id,
            dedupe_key=dedupe_key,
            recipient_email=recipient_user.email,
            recipient_user_id=recipient_user.id,
            template_key=template_key,
            subject=subject,
            status="skipped_preference",
        )
        db.add(log)
        db.flush()
        return log

    if not is_smtp_configured(settings):
        log = EmailDeliveryLog(
            organization_id=recipient_user.organization_id,
            dedupe_key=dedupe_key,
            recipient_email=recipient_user.email,
            recipient_user_id=recipient_user.id,
            template_key=template_key,
            subject=subject,
            status="skipped_unconfigured",
        )
        db.add(log)
        db.flush()
        return log

    email_msg = EmailMessage()
    email_msg["Subject"] = subject
    email_msg["From"] = settings.smtp_from_email.strip()
    email_msg["To"] = recipient_user.email
    email_msg.set_content(body)

    try:
        if settings.smtp_use_ssl:
            with smtplib.SMTP_SSL(settings.smtp_host.strip(), settings.smtp_port, timeout=10) as srv:
                if settings.smtp_username.strip():
                    srv.login(settings.smtp_username.strip(), settings.smtp_password)
                srv.send_message(email_msg)
        else:
            with smtplib.SMTP(settings.smtp_host.strip(), settings.smtp_port, timeout=10) as srv:
                if settings.smtp_use_tls:
                    srv.starttls()
                if settings.smtp_username.strip():
                    srv.login(settings.smtp_username.strip(), settings.smtp_password)
                srv.send_message(email_msg)

        log = EmailDeliveryLog(
            organization_id=recipient_user.organization_id,
            dedupe_key=dedupe_key,
            recipient_email=recipient_user.email,
            recipient_user_id=recipient_user.id,
            template_key=template_key,
            subject=subject,
            status="sent",
            sent_at=datetime.now(timezone.utc),
        )
    except Exception as exc:
        # Sanitize exception string so credentials or auth secrets are never persisted
        err_text = f"{type(exc).__name__}: SMTP delivery error"
        log = EmailDeliveryLog(
            organization_id=recipient_user.organization_id,
            dedupe_key=dedupe_key,
            recipient_email=recipient_user.email,
            recipient_user_id=recipient_user.id,
            template_key=template_key,
            subject=subject,
            status="failed",
            error_message=err_text,
        )

    db.add(log)
    db.flush()
    return log

