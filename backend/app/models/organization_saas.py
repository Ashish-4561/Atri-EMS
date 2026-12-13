from __future__ import annotations

from datetime import datetime
from enum import StrEnum
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    TRIAL = "trial"
    PAST_DUE = "past_due"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"


DEFAULT_SUBSCRIPTION_PLANS: tuple[dict[str, object], ...] = (
    {
        "code": "standard",
        "name": "Standard SaaS",
        "description": "Default unrestricted workspace plan for Atri EMS organizations.",
        "max_branches": None,
        "max_employees": None,
        "max_users": None,
        "features_json": {
            "tasks": True,
            "checklists": True,
            "fms": True,
            "reports": True,
            "automation": True,
            "ai_assistant": True,
        },
        "is_active": True,
    },
    {
        "code": "starter",
        "name": "Starter",
        "description": "Subscription-ready starter tier placeholder (future billing integration).",
        "max_branches": 3,
        "max_employees": 50,
        "max_users": 50,
        "features_json": {
            "tasks": True,
            "checklists": True,
            "fms": True,
            "reports": True,
            "automation": True,
            "ai_assistant": True,
        },
        "is_active": True,
    },
    {
        "code": "growth",
        "name": "Growth",
        "description": "Subscription-ready multi-branch growth tier placeholder.",
        "max_branches": 15,
        "max_employees": 250,
        "max_users": 250,
        "features_json": {
            "tasks": True,
            "checklists": True,
            "fms": True,
            "reports": True,
            "automation": True,
            "ai_assistant": True,
        },
        "is_active": True,
    },
    {
        "code": "enterprise",
        "name": "Enterprise",
        "description": "Subscription-ready enterprise tier with custom capacity.",
        "max_branches": None,
        "max_employees": None,
        "max_users": None,
        "features_json": {
            "tasks": True,
            "checklists": True,
            "fms": True,
            "reports": True,
            "automation": True,
            "ai_assistant": True,
        },
        "is_active": True,
    },
)


class SubscriptionPlan(TimestampMixin, Base):
    """Future-ready subscription plan catalog (no billing or quota blocking enabled yet)."""

    __tablename__ = "subscription_plans"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_branches: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_employees: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_users: Mapped[int | None] = mapped_column(Integer, nullable=True)
    features_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Organization(TimestampMixin, Base):
    """Tenant organization owning branches, employees, workflows, and operational records."""

    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    owner_name: Mapped[str] = mapped_column(String(150), nullable=False)
    business_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    phone_number: Mapped[str] = mapped_column(String(30), nullable=False)

    subscription_plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    subscription_status: Mapped[str] = mapped_column(
        String(30),
        index=True,
        nullable=False,
        default=SubscriptionStatus.ACTIVE.value,
    )
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    subscription_starts_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    subscription_ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    max_branches_override: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_employees_override: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    subscription_plan: Mapped["SubscriptionPlan"] = relationship("SubscriptionPlan", lazy="joined")
