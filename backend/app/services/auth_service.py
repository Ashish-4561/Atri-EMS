from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    needs_password_rehash,
    verify_password,
)
from app.db.seed import (
    generate_unique_org_slug,
    seed_organization_defaults,
    seed_roles,
    seed_subscription_plans,
)
from app.models.organization_saas import Organization, SubscriptionStatus
from app.models.refresh_token import RefreshToken
from app.models.role import Role, RoleCode
from app.models.user import User
from app.schemas.auth import RegisterOrganizationRequest
from app.services import audit_service
from app.services.errors import ConflictError


class AuthenticationError(Exception):
    """Raised when credentials or session tokens are invalid."""


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Validate credentials and return the active user."""
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(password, user.password_hash):
        raise AuthenticationError("Invalid email or password.")

    if not user.is_active:
        raise AuthenticationError("Account is deactivated. Contact an administrator.")

    if user.organization is None or not user.organization.is_active:
        raise AuthenticationError("Organization account is deactivated or unavailable.")

    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    user.last_login_at = datetime.now(timezone.utc)
    audit_service.record_audit(
        db,
        event_type="user.login",
        entity_type="user",
        entity_id=user.id,
        actor=user,
        branch_id=user.employee.branch_id if user.employee else None,
        department_id=user.employee.department_id if user.employee else None,
        description=f"User {user.email} signed in",
        changes={"email": user.email, "role": user.role.code},
    )
    db.commit()
    db.refresh(user)
    return user


def issue_token_pair(
    db: Session,
    user: User,
    settings: Settings,
) -> tuple[str, str, int]:
    """Issue a new JWT access token and persisted refresh token."""
    access_token, expires_in = create_access_token(
        subject=str(user.id),
        role_code=user.role.code,
        settings=settings,
        organization_id=str(user.organization_id),
    )
    raw_refresh = generate_refresh_token()
    refresh_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(refresh_record)
    db.commit()
    return access_token, raw_refresh, expires_in


def refresh_session(
    db: Session,
    raw_refresh_token: str,
    settings: Settings,
) -> tuple[User, str, str, int]:
    """Validate and rotate a refresh token."""
    token_digest = hash_refresh_token(raw_refresh_token)
    token_record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_digest))

    now = datetime.now(timezone.utc)
    if token_record is None or token_record.revoked_at is not None:
        raise AuthenticationError("Refresh token is invalid or revoked.")

    if _ensure_utc(token_record.expires_at) <= now:
        raise AuthenticationError("Refresh token has expired.")

    user = db.get(User, token_record.user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User account is unavailable or inactive.")

    token_record.revoked_at = now
    db.add(token_record)

    access_token, new_refresh_token, expires_in = issue_token_pair(db, user, settings)
    return user, access_token, new_refresh_token, expires_in


def revoke_refresh_token(db: Session, raw_refresh_token: str) -> None:
    """Revoke a refresh token if it exists and is active."""
    token_digest = hash_refresh_token(raw_refresh_token)
    token_record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_digest))
    if token_record is not None and token_record.revoked_at is None:
        token_record.revoked_at = datetime.now(timezone.utc)
        user = db.get(User, token_record.user_id)
        audit_service.record_audit(
            db,
            event_type="user.logout",
            entity_type="user",
            entity_id=token_record.user_id,
            actor=user,
            actor_user_id=token_record.user_id,
            branch_id=user.employee.branch_id if user and user.employee else None,
            department_id=user.employee.department_id if user and user.employee else None,
            description=f"User {user.email if user else token_record.user_id} signed out",
        )
        db.commit()


def change_user_password(
    db: Session,
    user: User,
    current_password: str,
    new_password: str,
) -> None:
    """Change a user's password and revoke existing active refresh tokens."""
    if not verify_password(current_password, user.password_hash):
        raise AuthenticationError("Current password is incorrect.")

    user.password_hash = hash_password(new_password)
    now = datetime.now(timezone.utc)
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    audit_service.record_audit(
        db,
        event_type="user.password_changed",
        entity_type="user",
        entity_id=user.id,
        actor=user,
        branch_id=user.employee.branch_id if user.employee else None,
        department_id=user.employee.department_id if user.employee else None,
        description=f"User {user.email} changed their password",
    )
    db.add(user)
    db.commit()


def register_organization(
    db: Session,
    payload: RegisterOrganizationRequest,
) -> User:
    """Register a new SaaS organization, owner user (Super Admin), and default workspace settings."""
    email = payload.business_email.strip().lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise ConflictError("An account with this business email already exists.")

    roles = seed_roles(db)
    plans = seed_subscription_plans(db)
    standard_plan = plans["standard"]

    org = Organization(
        name=payload.organization_name.strip(),
        slug=generate_unique_org_slug(db, payload.organization_name),
        owner_name=payload.owner_name.strip(),
        business_email=email,
        phone_number=payload.phone_number.strip(),
        subscription_plan_id=standard_plan.id,
        subscription_status=SubscriptionStatus.ACTIVE.value,
        trial_ends_at=None,
        is_active=True,
    )
    db.add(org)
    db.flush()

    super_admin_role: Role = roles[RoleCode.SUPER_ADMIN.value]
    owner_user = User(
        email=email,
        full_name=payload.owner_name.strip(),
        password_hash=hash_password(payload.password),
        role_id=super_admin_role.id,
        organization_id=org.id,
        is_active=True,
    )
    db.add(owner_user)
    db.flush()

    seed_organization_defaults(db, org.id, include_fms_blueprints=False)

    audit_service.record_audit(
        db,
        event_type="organization.registered",
        entity_type="organization",
        entity_id=org.id,
        actor=owner_user,
        organization_id=org.id,
        description=f"Registered organization '{org.name}' with owner account {owner_user.email}",
        changes={
            "organization_name": org.name,
            "slug": org.slug,
            "business_email": email,
            "subscription_plan": standard_plan.code,
        },
    )
    db.commit()
    db.refresh(owner_user)
    return owner_user
