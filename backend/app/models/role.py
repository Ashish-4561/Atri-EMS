from __future__ import annotations

from enum import StrEnum
import uuid

from sqlalchemy import Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class RoleCode(StrEnum):
    """Canonical role identifiers enforced across backend and frontend."""

    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    BRANCH_MANAGER = "branch_manager"
    DEPARTMENT_MANAGER = "department_manager"
    EMPLOYEE = "employee"


ROLE_DEFINITIONS: tuple[dict[str, object], ...] = (
    {
        "code": RoleCode.SUPER_ADMIN.value,
        "name": "Super Admin",
        "description": "Full system access across all branches, administrators, and reports.",
        "hierarchy_level": 100,
    },
    {
        "code": RoleCode.ADMIN.value,
        "name": "Admin",
        "description": "Manage assigned branches, employees, departments, and operations.",
        "hierarchy_level": 80,
    },
    {
        "code": RoleCode.BRANCH_MANAGER.value,
        "name": "Branch Manager",
        "description": "Manage assigned branch operations, employees, and task verification.",
        "hierarchy_level": 60,
    },
    {
        "code": RoleCode.DEPARTMENT_MANAGER.value,
        "name": "Department Manager",
        "description": "Manage department employees, task assignments, and department performance.",
        "hierarchy_level": 40,
    },
    {
        "code": RoleCode.EMPLOYEE.value,
        "name": "Employee",
        "description": "Execute assigned tasks, submit completion evidence, and view notifications.",
        "hierarchy_level": 20,
    },
)


class Role(TimestampMixin, Base):
    """System role definition for RBAC."""

    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    hierarchy_level: Mapped[int] = mapped_column(Integer, nullable=False, default=20)

    users: Mapped[list["User"]] = relationship("User", back_populates="role")
