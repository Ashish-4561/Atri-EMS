from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.branch import Branch
from app.models.employee import Employee
from app.models.organization_saas import Organization
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.auth import OrganizationProfileOut, OrganizationUpdateRequest
from app.services import audit_service

router = APIRouter(prefix="/organization", tags=["Organization Profile"])


def _build_profile(db: Session, org: Organization) -> OrganizationProfileOut:
    branch_count = int(
        db.scalar(select(func.count(Branch.id)).where(Branch.organization_id == org.id)) or 0
    )
    employee_count = int(
        db.scalar(select(func.count(Employee.id)).where(Employee.organization_id == org.id)) or 0
    )
    user_count = int(
        db.scalar(select(func.count(User.id)).where(User.organization_id == org.id)) or 0
    )
    return OrganizationProfileOut(
        id=org.id,
        name=org.name,
        slug=org.slug,
        owner_name=org.owner_name,
        business_email=org.business_email,
        phone_number=org.phone_number,
        subscription_status=org.subscription_status,
        is_active=org.is_active,
        created_at=org.created_at,
        subscription_plan=org.subscription_plan,
        branch_count=branch_count,
        employee_count=employee_count,
        user_count=user_count,
    )


@router.get("/current", response_model=OrganizationProfileOut)
def get_current_organization(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationProfileOut:
    """Return the authenticated user's organization profile and subscription-ready metadata."""
    return _build_profile(db, current_user.organization)


@router.patch("/current", response_model=OrganizationProfileOut)
def update_current_organization(
    payload: OrganizationUpdateRequest,
    current_user: User = Depends(require_roles(RoleCode.SUPER_ADMIN)),
    db: Session = Depends(get_db),
) -> OrganizationProfileOut:
    """Update editable organization profile details (Super Admin only)."""
    org = current_user.organization
    changes: dict[str, object] = {}
    if payload.name is not None and payload.name.strip() != org.name:
        changes["name"] = {"before": org.name, "after": payload.name.strip()}
        org.name = payload.name.strip()
    if payload.owner_name is not None and payload.owner_name.strip() != org.owner_name:
        changes["owner_name"] = {"before": org.owner_name, "after": payload.owner_name.strip()}
        org.owner_name = payload.owner_name.strip()
    if payload.phone_number is not None and payload.phone_number.strip() != org.phone_number:
        changes["phone_number"] = {
            "before": org.phone_number,
            "after": payload.phone_number.strip(),
        }
        org.phone_number = payload.phone_number.strip()

    if changes:
        audit_service.record_audit(
            db,
            event_type="organization.updated",
            entity_type="organization",
            entity_id=org.id,
            actor=current_user,
            organization_id=org.id,
            description=f"Updated organization profile '{org.name}'",
            changes=changes,
        )
        db.add(org)
        db.commit()
        db.refresh(org)

    return _build_profile(db, org)
