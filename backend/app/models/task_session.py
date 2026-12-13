from __future__ import annotations

from datetime import time
import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Time, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

DEFAULT_TASK_SESSIONS: tuple[dict[str, object], ...] = (
    {
        "code": "SESSION_11_15",
        "name": "11 AM – 3 PM",
        "start_time": time(11, 0),
        "end_time": time(15, 0),
        "display_order": 1,
    },
    {
        "code": "SESSION_15_19",
        "name": "3 PM – 7 PM",
        "start_time": time(15, 0),
        "end_time": time(19, 0),
        "display_order": 2,
    },
    {
        "code": "ANYTIME",
        "name": "Anytime",
        "start_time": None,
        "end_time": None,
        "display_order": 3,
    },
)


class TaskSession(TimestampMixin, Base):
    """Configurable daily operational time slot (e.g. 11 AM - 3 PM, 3 PM - 7 PM, Anytime)."""

    __tablename__ = "task_sessions"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_task_sessions_org_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
