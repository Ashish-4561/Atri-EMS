from __future__ import annotations

from datetime import datetime, timezone
import uuid

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.branch import Branch
from app.models.employee import Employee, UserBranchScope
from app.models.refresh_token import RefreshToken
from app.models.role import Role, RoleCode
from app.models.user import User
from app.schemas.organization import (
    BranchRef,
    EmployeeCreateAccountRequest,
    EmployeeRef,
    UserCreate,
    UserManageOut,
    UserUpdate,
)
from app.services import audit_service
from app.services.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.services.organization_service import get_accessible_branch_ids, get_employee
from app.services.pagination import paginate_select

_PRIVILEGED_ROLES = {RoleCode.SUPER_ADMIN.value, RoleCode.ADMIN.value}


def _assert_role_assignment_allowed(actor: User, target_role_code: str) -> None:
    if actor.role.code != RoleCode.SUPER_ADMIN.value and target_role_code in _PRIVILEGED_ROLES:
        raise ForbiddenError("Only Super Admin can assign Super Admin or Admin roles.")


def _assert_can_manage_user(actor: User, target_user: User) -> None:
    if actor.role.code != RoleCode.SUPER_ADMIN.value:
        if target_user.role.code in _PRIVILEGED_ROLES and target_user.id != actor.id:
            raise ForbiddenError("Only Super Admin can manage Admin or Super Admin accounts.")
        allowed_branches = get_accessible_branch_ids(actor) or set()
        target_branches = {scope.branch_id for scope in target_user.branch_scopes}
        if target_user.employee is not None:
            target_branches.add(target_user.employee.branch_id)
        if target_branches and not (target_branches & allowed_branches):
            raise ForbiddenError("You do not have permission to manage users outside your branches.")


def _sync_user_branch_scopes(
    db: Session,
    actor: User,
    user: User,
    branch_ids: list[uuid.UUID],
) -> None:
    unique_ids = list(dict.fromkeys(branch_ids))
    allowed = get_accessible_branch_ids(actor)
    for branch_id in unique_ids:
        branch = db.get(Branch, branch_id)
        if branch is None or branch.organization_id != actor.organization_id:
            raise NotFoundError("Selected branch not found.")
        if allowed is not None and branch_id not in allowed:
            raise ForbiddenError("Cannot assign a branch outside your authorized scope.")

    db.execute(delete(UserBranchScope).where(UserBranchScope.user_id == user.id))
    for branch_id in unique_ids:
        db.add(UserBranchScope(user_id=user.id, branch_id=branch_id))


def serialize_user_manage(user: User) -> UserManageOut:
    """Convert a User ORM instance into UserManageOut with branch scopes and linked employee."""
    assigned_branches = [
        BranchRef.model_validate(scope.branch)
        for scope in user.branch_scopes
        if scope.branch is not None
    ]
    linked_emp = EmployeeRef.model_validate(user.employee) if user.employee is not None else None
    return UserManageOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        updated_at=user.updated_at,
        role=user.role,
        employee=linked_emp,
        assigned_branches=assigned_branches,
    )


def list_users(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    role_code: RoleCode | None = None,
    branch_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[User], int, int]:
    stmt = (
        select(User)
        .join(Role)
        .where(User.organization_id == actor.organization_id)
        .order_by(User.full_name.asc())
    )

    if actor.role.code != RoleCode.SUPER_ADMIN.value:
        stmt = stmt.where(Role.code.notin_(_PRIVILEGED_ROLES))
        allowed = get_accessible_branch_ids(actor) or set()
        if not allowed:
            return [], 0, 1
        scoped_via_branch = select(UserBranchScope.user_id).where(
            UserBranchScope.branch_id.in_(allowed)
        )
        scoped_via_emp = select(Employee.user_id).where(
            Employee.user_id.is_not(None),
            Employee.branch_id.in_(allowed),
        )
        stmt = stmt.where(or_(User.id.in_(scoped_via_branch), User.id.in_(scoped_via_emp)))

    if role_code is not None:
        stmt = stmt.where(Role.code == role_code.value)
    if branch_id is not None:
        in_scope = select(UserBranchScope.user_id).where(UserBranchScope.branch_id == branch_id)
        in_emp = select(Employee.user_id).where(
            Employee.user_id.is_not(None),
            Employee.branch_id == branch_id,
        )
        stmt = stmt.where(or_(User.id.in_(in_scope), User.id.in_(in_emp)))
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(User.full_name.ilike(pattern), User.email.ilike(pattern)))

    return paginate_select(db, stmt, page, page_size)


def get_user(db: Session, actor: User, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None or user.organization_id != actor.organization_id:
        raise NotFoundError("User not found.")
    _assert_can_manage_user(actor, user)
    return user


def create_user(db: Session, actor: User, payload: UserCreate) -> User:
    _assert_role_assignment_allowed(actor, payload.role_code.value)

    if db.scalar(select(User).where(User.email == payload.email)) is not None:
        raise ConflictError(f"User with email '{payload.email}' already exists.")

    role = db.scalar(select(Role).where(Role.code == payload.role_code.value))
    if role is None:
        raise NotFoundError("Requested role does not exist.")

    employee: Employee | None = None
    if payload.employee_id is not None:
        employee = get_employee(db, actor, payload.employee_id)
        if employee.user_id is not None:
            raise ConflictError("Selected employee is already linked to another user account.")

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        organization_id=actor.organization_id,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()

    if employee is not None:
        employee.user_id = user.id

    branch_ids = list(payload.branch_ids)
    if employee is not None and not branch_ids and payload.role_code == RoleCode.BRANCH_MANAGER:
        branch_ids = [employee.branch_id]
    if branch_ids:
        _sync_user_branch_scopes(db, actor, user, branch_ids)

    audit_service.record_audit(
        db,
        event_type="user.created",
        entity_type="user",
        entity_id=user.id,
        actor=actor,
        branch_id=employee.branch_id if employee is not None else (branch_ids[0] if branch_ids else None),
        department_id=employee.department_id if employee is not None else None,
        description=f"Created user account {user.email} with role {role.code}",
        changes={
            "after": {
                "email": user.email,
                "full_name": user.full_name,
                "role_code": role.code,
                "is_active": user.is_active,
                "employee_id": str(employee.id) if employee is not None else None,
                "branch_ids": [str(bid) for bid in branch_ids],
            }
        },
    )

    db.commit()
    db.refresh(user)
    return user


def update_user(
    db: Session,
    actor: User,
    user_id: uuid.UUID,
    payload: UserUpdate,
) -> User:
    user = get_user(db, actor, user_id)

    before_state = {
        "full_name": user.full_name,
        "role_code": user.role.code,
        "is_active": user.is_active,
        "employee_id": str(user.employee.id) if user.employee is not None else None,
        "branch_ids": sorted(str(scope.branch_id) for scope in user.branch_scopes),
    }

    if payload.is_active is False and user.id == actor.id:
        raise BadRequestError("You cannot deactivate your own account.")

    role_changed_to: str | None = None
    if payload.role_code is not None and payload.role_code.value != user.role.code:
        if user.id == actor.id:
            raise BadRequestError("You cannot change your own role.")
        _assert_role_assignment_allowed(actor, payload.role_code.value)
        new_role = db.scalar(select(Role).where(Role.code == payload.role_code.value))
        if new_role is None:
            raise NotFoundError("Requested role does not exist.")
        user.role_id = new_role.id
        role_changed_to = new_role.code

    if payload.full_name is not None:
        user.full_name = payload.full_name

    if payload.is_active is not None:
        user.is_active = payload.is_active
        if not payload.is_active:
            now = datetime.now(timezone.utc)
            db.execute(
                update(RefreshToken)
                .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
                .values(revoked_at=now)
            )

    if payload.unlink_employee and user.employee is not None:
        user.employee.user_id = None
    elif payload.employee_id is not None:
        employee = get_employee(db, actor, payload.employee_id)
        if employee.user_id is not None and employee.user_id != user.id:
            raise ConflictError("Selected employee is already linked to another user account.")
        if user.employee is not None and user.employee.id != employee.id:
            user.employee.user_id = None
        employee.user_id = user.id

    if payload.branch_ids is not None:
        _sync_user_branch_scopes(db, actor, user, payload.branch_ids)

    db.flush()
    after_employee = db.scalar(select(Employee).where(Employee.user_id == user.id))
    after_branch_ids = sorted(
        str(bid)
        for bid in db.scalars(
            select(UserBranchScope.branch_id).where(UserBranchScope.user_id == user.id)
        ).all()
    )
    after_role_code = role_changed_to if role_changed_to is not None else before_state["role_code"]
    after_state = {
        "full_name": user.full_name,
        "role_code": after_role_code,
        "is_active": user.is_active,
        "employee_id": str(after_employee.id) if after_employee is not None else None,
        "branch_ids": after_branch_ids,
    }
    scope_branch_id = (
        after_employee.branch_id
        if after_employee is not None
        else (uuid.UUID(after_branch_ids[0]) if after_branch_ids else None)
    )
    scope_department_id = after_employee.department_id if after_employee is not None else None

    if role_changed_to is not None:
        audit_service.record_audit(
            db,
            event_type="user.role_changed",
            entity_type="user",
            entity_id=user.id,
            actor=actor,
            branch_id=scope_branch_id,
            department_id=scope_department_id,
            description=f"Changed role for {user.email} from {before_state['role_code']} to {role_changed_to}",
            changes={
                "before": {"role_code": before_state["role_code"]},
                "after": {"role_code": role_changed_to},
            },
        )

    audit_service.record_audit(
        db,
        event_type="user.updated",
        entity_type="user",
        entity_id=user.id,
        actor=actor,
        branch_id=scope_branch_id,
        department_id=scope_department_id,
        description=f"Updated user account {user.email}",
        changes={"before": before_state, "after": after_state},
    )

    db.commit()
    db.expire(user)
    return db.get(User, user.id)  # type: ignore[return-value]


def reset_user_password(
    db: Session,
    actor: User,
    user_id: uuid.UUID,
    new_password: str,
) -> None:
    user = get_user(db, actor, user_id)
    user.password_hash = hash_password(new_password)
    now = datetime.now(timezone.utc)
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    audit_service.record_audit(
        db,
        event_type="user.password_reset",
        entity_type="user",
        entity_id=user.id,
        actor=actor,
        branch_id=user.employee.branch_id if user.employee is not None else None,
        department_id=user.employee.department_id if user.employee is not None else None,
        description=f"Administrator reset password for {user.email}",
        changes={"user_email": user.email, "revoked_active_sessions": True},
    )
    db.commit()


def create_account_for_employee(
    db: Session,
    actor: User,
    employee_id: uuid.UUID,
    payload: EmployeeCreateAccountRequest,
) -> Employee:
    employee = get_employee(db, actor, employee_id)
    if employee.user_id is not None:
        raise ConflictError("This employee already has a linked login account.")

    user_payload = UserCreate(
        email=employee.email,
        full_name=employee.full_name,
        password=payload.password,
        role_code=payload.role_code,
        is_active=employee.is_active,
        employee_id=employee.id,
        branch_ids=payload.branch_ids,
    )
    user = create_user(db, actor, user_payload)
    audit_service.record_audit(
        db,
        event_type="employee.account_provisioned",
        entity_type="employee",
        entity_id=employee.id,
        actor=actor,
        branch_id=employee.branch_id,
        department_id=employee.department_id,
        description=f"Provisioned login account {user.email} for employee {employee.employee_code}",
        changes={
            "employee_code": employee.employee_code,
            "user_id": str(user.id),
            "role_code": payload.role_code.value,
        },
    )
    db.commit()
    db.refresh(employee)
    return employee
