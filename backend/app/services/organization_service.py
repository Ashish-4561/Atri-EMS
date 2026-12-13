from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.branch import Branch
from app.models.department import Department
from app.models.designation import Designation
from app.models.employee import Employee, UserBranchScope
from app.models.role import RoleCode
from app.models.user import User
from app.schemas.organization import (
    BranchCreate,
    BranchUpdate,
    DepartmentCreate,
    DepartmentUpdate,
    DesignationCreate,
    DesignationUpdate,
    EmployeeCreate,
    EmployeeUpdate,
)
from app.services import audit_service
from app.services.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.services.pagination import paginate_select


def get_accessible_branch_ids(actor: User) -> set[uuid.UUID] | None:
    """Return allowed branch UUIDs for actor, or None for unrestricted Super Admin access."""
    if actor.role.code == RoleCode.SUPER_ADMIN.value:
        return None
    branch_ids = {scope.branch_id for scope in actor.branch_scopes}
    if actor.employee is not None:
        branch_ids.add(actor.employee.branch_id)
    return branch_ids


def _assert_branch_access(actor: User, branch_id: uuid.UUID) -> None:
    allowed = get_accessible_branch_ids(actor)
    if allowed is not None and branch_id not in allowed:
        raise ForbiddenError("You do not have permission to manage this branch.")


# --- Branches ---


def list_branches(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Branch], int, int]:
    stmt = (
        select(Branch)
        .where(Branch.organization_id == actor.organization_id)
        .order_by(Branch.name.asc())
    )
    allowed = get_accessible_branch_ids(actor)
    if allowed is not None:
        if not allowed:
            return [], 0, 1
        stmt = stmt.where(Branch.id.in_(allowed))

    if is_active is not None:
        stmt = stmt.where(Branch.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Branch.code.ilike(pattern),
                Branch.name.ilike(pattern),
                Branch.city.ilike(pattern),
            )
        )
    return paginate_select(db, stmt, page, page_size)


def get_branch(db: Session, actor: User, branch_id: uuid.UUID) -> Branch:
    branch = db.get(Branch, branch_id)
    if branch is None or branch.organization_id != actor.organization_id:
        raise NotFoundError("Branch not found.")
    _assert_branch_access(actor, branch.id)
    return branch


def create_branch(db: Session, actor: User, payload: BranchCreate) -> Branch:
    existing = db.scalar(
        select(Branch).where(
            Branch.organization_id == actor.organization_id,
            Branch.code == payload.code,
        )
    )
    if existing is not None:
        raise ConflictError(f"Branch code '{payload.code}' already exists.")

    branch = Branch(organization_id=actor.organization_id, **payload.model_dump())
    db.add(branch)
    db.flush()

    if actor.role.code == RoleCode.ADMIN.value:
        db.add(UserBranchScope(user_id=actor.id, branch_id=branch.id))

    audit_service.record_audit(
        db,
        event_type="branch.created",
        entity_type="branch",
        entity_id=branch.id,
        actor=actor,
        branch_id=branch.id,
        description=f"Created branch {branch.name} ({branch.code})",
        changes={"after": payload.model_dump(mode="json")},
    )

    db.commit()
    db.refresh(branch)
    return branch


def update_branch(
    db: Session,
    actor: User,
    branch_id: uuid.UUID,
    payload: BranchUpdate,
) -> Branch:
    branch = get_branch(db, actor, branch_id)
    updates = payload.model_dump(exclude_unset=True)
    before_snapshot = {field: getattr(branch, field) for field in updates}

    if "code" in updates and updates["code"] != branch.code:
        dup = db.scalar(
            select(Branch).where(
                Branch.organization_id == actor.organization_id,
                Branch.code == updates["code"],
            )
        )
        if dup is not None:
            raise ConflictError(f"Branch code '{updates['code']}' already exists.")

    for field, value in updates.items():
        setattr(branch, field, value)

    audit_service.record_audit(
        db,
        event_type="branch.updated",
        entity_type="branch",
        entity_id=branch.id,
        actor=actor,
        branch_id=branch.id,
        description=f"Updated branch {branch.name} ({branch.code})",
        changes={"before": before_snapshot, "after": updates},
    )

    db.commit()
    db.refresh(branch)
    return branch


# --- Departments ---


def list_departments(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Department], int, int]:
    stmt = (
        select(Department)
        .where(Department.organization_id == actor.organization_id)
        .order_by(Department.name.asc())
    )
    if is_active is not None:
        stmt = stmt.where(Department.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Department.code.ilike(pattern),
                Department.name.ilike(pattern),
            )
        )
    return paginate_select(db, stmt, page, page_size)


def get_department(db: Session, actor: User, department_id: uuid.UUID) -> Department:
    department = db.get(Department, department_id)
    if department is None or department.organization_id != actor.organization_id:
        raise NotFoundError("Department not found.")
    return department


def create_department(
    db: Session,
    payload: DepartmentCreate,
    actor: User,
) -> Department:
    existing = db.scalar(
        select(Department).where(
            Department.organization_id == actor.organization_id,
            Department.code == payload.code,
        )
    )
    if existing is not None:
        raise ConflictError(f"Department code '{payload.code}' already exists.")

    department = Department(organization_id=actor.organization_id, **payload.model_dump())
    db.add(department)
    db.flush()
    audit_service.record_audit(
        db,
        event_type="department.created",
        entity_type="department",
        entity_id=department.id,
        actor=actor,
        department_id=department.id,
        description=f"Created department {department.name} ({department.code})",
        changes={"after": payload.model_dump(mode="json")},
    )
    db.commit()
    db.refresh(department)
    return department


def update_department(
    db: Session,
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    actor: User,
) -> Department:
    department = get_department(db, actor, department_id)
    updates = payload.model_dump(exclude_unset=True)
    before_snapshot = {field: getattr(department, field) for field in updates}

    if "code" in updates and updates["code"] != department.code:
        dup = db.scalar(
            select(Department).where(
                Department.organization_id == actor.organization_id,
                Department.code == updates["code"],
            )
        )
        if dup is not None:
            raise ConflictError(f"Department code '{updates['code']}' already exists.")

    for field, value in updates.items():
        setattr(department, field, value)

    audit_service.record_audit(
        db,
        event_type="department.updated",
        entity_type="department",
        entity_id=department.id,
        actor=actor,
        department_id=department.id,
        description=f"Updated department {department.name} ({department.code})",
        changes={"before": before_snapshot, "after": updates},
    )

    db.commit()
    db.refresh(department)
    return department


# --- Designations ---


def list_designations(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    department_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Designation], int, int]:
    stmt = (
        select(Designation)
        .where(Designation.organization_id == actor.organization_id)
        .order_by(Designation.name.asc())
    )
    if department_id is not None:
        stmt = stmt.where(Designation.department_id == department_id)
    if is_active is not None:
        stmt = stmt.where(Designation.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Designation.code.ilike(pattern),
                Designation.name.ilike(pattern),
            )
        )
    return paginate_select(db, stmt, page, page_size)


def get_designation(db: Session, actor: User, designation_id: uuid.UUID) -> Designation:
    designation = db.get(Designation, designation_id)
    if designation is None or designation.organization_id != actor.organization_id:
        raise NotFoundError("Designation not found.")
    return designation


def create_designation(
    db: Session,
    payload: DesignationCreate,
    actor: User,
) -> Designation:
    existing = db.scalar(
        select(Designation).where(
            Designation.organization_id == actor.organization_id,
            Designation.code == payload.code,
        )
    )
    if existing is not None:
        raise ConflictError(f"Designation code '{payload.code}' already exists.")

    if payload.department_id is not None:
        get_department(db, actor, payload.department_id)

    designation = Designation(organization_id=actor.organization_id, **payload.model_dump())
    db.add(designation)
    db.flush()
    audit_service.record_audit(
        db,
        event_type="designation.created",
        entity_type="designation",
        entity_id=designation.id,
        actor=actor,
        department_id=designation.department_id,
        description=f"Created designation {designation.name} ({designation.code})",
        changes={"after": payload.model_dump(mode="json")},
    )
    db.commit()
    db.refresh(designation)
    return designation


def update_designation(
    db: Session,
    designation_id: uuid.UUID,
    payload: DesignationUpdate,
    actor: User,
) -> Designation:
    designation = get_designation(db, actor, designation_id)
    updates = payload.model_dump(exclude_unset=True)
    before_snapshot = {field: getattr(designation, field) for field in updates}

    if "code" in updates and updates["code"] != designation.code:
        dup = db.scalar(
            select(Designation).where(
                Designation.organization_id == actor.organization_id,
                Designation.code == updates["code"],
            )
        )
        if dup is not None:
            raise ConflictError(f"Designation code '{updates['code']}' already exists.")

    if "department_id" in updates and updates["department_id"] is not None:
        get_department(db, actor, updates["department_id"])

    for field, value in updates.items():
        setattr(designation, field, value)

    audit_service.record_audit(
        db,
        event_type="designation.updated",
        entity_type="designation",
        entity_id=designation.id,
        actor=actor,
        department_id=designation.department_id,
        description=f"Updated designation {designation.name} ({designation.code})",
        changes={"before": before_snapshot, "after": updates},
    )

    db.commit()
    db.refresh(designation)
    return designation


# --- Employees ---


def _validate_employee_relations(
    db: Session,
    *,
    organization_id: uuid.UUID,
    branch_id: uuid.UUID,
    department_id: uuid.UUID,
    designation_id: uuid.UUID,
    reporting_manager_id: uuid.UUID | None,
    employee_id: uuid.UUID | None = None,
) -> None:
    branch = db.get(Branch, branch_id)
    if branch is None or branch.organization_id != organization_id:
        raise NotFoundError("Selected branch not found.")
    dept = db.get(Department, department_id)
    if dept is None or dept.organization_id != organization_id:
        raise NotFoundError("Selected department not found.")
    desig = db.get(Designation, designation_id)
    if desig is None or desig.organization_id != organization_id:
        raise NotFoundError("Selected designation not found.")
    if reporting_manager_id is not None:
        if employee_id is not None and reporting_manager_id == employee_id:
            raise BadRequestError("An employee cannot report to themselves.")
        mgr = db.get(Employee, reporting_manager_id)
        if mgr is None or mgr.organization_id != organization_id:
            raise NotFoundError("Selected reporting manager not found.")


def list_employees(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    designation_id: uuid.UUID | None = None,
    has_user_account: bool | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Employee], int, int]:
    stmt = (
        select(Employee)
        .where(Employee.organization_id == actor.organization_id)
        .order_by(Employee.full_name.asc())
    )
    role_code = actor.role.code

    if role_code == RoleCode.EMPLOYEE.value:
        if actor.employee is None:
            return [], 0, 1
        stmt = stmt.where(Employee.id == actor.employee.id)
    elif role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if actor.employee is None:
            return [], 0, 1
        stmt = stmt.where(
            Employee.branch_id == actor.employee.branch_id,
            Employee.department_id == actor.employee.department_id,
        )
    elif role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        allowed = get_accessible_branch_ids(actor)
        if not allowed:
            return [], 0, 1
        stmt = stmt.where(Employee.branch_id.in_(allowed))

    if branch_id is not None:
        stmt = stmt.where(Employee.branch_id == branch_id)
    if department_id is not None:
        stmt = stmt.where(Employee.department_id == department_id)
    if designation_id is not None:
        stmt = stmt.where(Employee.designation_id == designation_id)
    if has_user_account is True:
        stmt = stmt.where(Employee.user_id.is_not(None))
    elif has_user_account is False:
        stmt = stmt.where(Employee.user_id.is_(None))
    if is_active is not None:
        stmt = stmt.where(Employee.is_active == is_active)

    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Employee.employee_code.ilike(pattern),
                Employee.full_name.ilike(pattern),
                Employee.email.ilike(pattern),
                Employee.phone.ilike(pattern),
            )
        )
    return paginate_select(db, stmt, page, page_size)


def get_employee(db: Session, actor: User, employee_id: uuid.UUID) -> Employee:
    employee = db.get(Employee, employee_id)
    if employee is None or employee.organization_id != actor.organization_id:
        raise NotFoundError("Employee not found.")

    role_code = actor.role.code
    if role_code == RoleCode.EMPLOYEE.value:
        if actor.employee is None or actor.employee.id != employee.id:
            raise ForbiddenError("You can only view your own employee profile.")
    elif role_code == RoleCode.DEPARTMENT_MANAGER.value:
        if (
            actor.employee is None
            or actor.employee.branch_id != employee.branch_id
            or actor.employee.department_id != employee.department_id
        ):
            raise ForbiddenError("You can only view employees in your department.")
    elif role_code in (RoleCode.ADMIN.value, RoleCode.BRANCH_MANAGER.value):
        _assert_branch_access(actor, employee.branch_id)

    return employee


def create_employee(db: Session, actor: User, payload: EmployeeCreate) -> Employee:
    _validate_employee_relations(
        db,
        organization_id=actor.organization_id,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        designation_id=payload.designation_id,
        reporting_manager_id=payload.reporting_manager_id,
    )
    _assert_branch_access(actor, payload.branch_id)

    if (
        db.scalar(
            select(Employee).where(
                Employee.organization_id == actor.organization_id,
                Employee.employee_code == payload.employee_code,
            )
        )
        is not None
    ):
        raise ConflictError(f"Employee code '{payload.employee_code}' already exists.")
    if (
        db.scalar(
            select(Employee).where(
                Employee.organization_id == actor.organization_id,
                Employee.email == payload.email,
            )
        )
        is not None
    ):
        raise ConflictError(f"Employee email '{payload.email}' already exists.")

    employee = Employee(organization_id=actor.organization_id, **payload.model_dump())
    db.add(employee)
    db.flush()
    audit_service.record_audit(
        db,
        event_type="employee.created",
        entity_type="employee",
        entity_id=employee.id,
        actor=actor,
        branch_id=employee.branch_id,
        department_id=employee.department_id,
        description=f"Created employee {employee.full_name} ({employee.employee_code})",
        changes={"after": payload.model_dump(mode="json")},
    )
    db.commit()
    db.refresh(employee)
    return employee


def update_employee(
    db: Session,
    actor: User,
    employee_id: uuid.UUID,
    payload: EmployeeUpdate,
) -> Employee:
    employee = get_employee(db, actor, employee_id)
    updates = payload.model_dump(exclude_unset=True)
    before_snapshot = {field: getattr(employee, field) for field in updates}

    target_branch_id = updates.get("branch_id", employee.branch_id)
    _validate_employee_relations(
        db,
        organization_id=actor.organization_id,
        branch_id=target_branch_id,
        department_id=updates.get("department_id", employee.department_id),
        designation_id=updates.get("designation_id", employee.designation_id),
        reporting_manager_id=updates.get("reporting_manager_id", employee.reporting_manager_id),
        employee_id=employee.id,
    )
    _assert_branch_access(actor, target_branch_id)

    if "employee_code" in updates and updates["employee_code"] != employee.employee_code:
        if (
            db.scalar(
                select(Employee).where(
                    Employee.organization_id == actor.organization_id,
                    Employee.employee_code == updates["employee_code"],
                )
            )
            is not None
        ):
            raise ConflictError(f"Employee code '{updates['employee_code']}' already exists.")

    if "email" in updates and updates["email"] != employee.email:
        if (
            db.scalar(
                select(Employee).where(
                    Employee.organization_id == actor.organization_id,
                    Employee.email == updates["email"],
                )
            )
            is not None
        ):
            raise ConflictError(f"Employee email '{updates['email']}' already exists.")

    for field, value in updates.items():
        setattr(employee, field, value)

    audit_service.record_audit(
        db,
        event_type="employee.updated",
        entity_type="employee",
        entity_id=employee.id,
        actor=actor,
        branch_id=employee.branch_id,
        department_id=employee.department_id,
        description=f"Updated employee {employee.full_name} ({employee.employee_code})",
        changes={"before": before_snapshot, "after": updates},
    )

    db.commit()
    db.refresh(employee)
    return employee
