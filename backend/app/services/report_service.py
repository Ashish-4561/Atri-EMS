from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
import math
import uuid

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.models.branch import Branch
from app.models.checklist import (
    ChecklistInstance,
    ChecklistInstanceItem,
    ChecklistInstanceStatus,
    ChecklistTemplate,
)
from app.models.department import Department
from app.models.employee import Employee
from app.models.fms import (
    FmsFlowInstance,
    FmsFlowStatus,
    FmsFlowTemplate,
    FmsStageInstance,
    FmsStageStatus,
)
from app.models.role import RoleCode
from app.models.task import SubmissionReviewStatus, Task, TaskPriority, TaskStatus, TaskSubmission
from app.models.user import User
from app.schemas.reports import (
    BranchComparisonChartPoint,
    BranchPerformanceReportOut,
    BranchPerformanceRowOut,
    ChartPointOut,
    ChecklistGroupMetricOut,
    ChecklistReportOut,
    ChecklistReportRowOut,
    ChecklistSummaryOut,
    ChecklistTrendPointOut,
    DepartmentComparisonChartPoint,
    DepartmentPerformanceReportOut,
    DepartmentPerformanceRowOut,
    EmployeePerformanceReportOut,
    EmployeePerformanceRowOut,
    FmsBranchBreakdownOut,
    FmsReportOut,
    FmsReportRowOut,
    FmsReportSummaryOut,
    FmsStageBreakdownOut,
    FmsTemplateUsageOut,
    MisOverviewReportOut,
    ReportDatePreset,
    ReviewerActivityOut,
    ScopeMetaOut,
    TaskPerformanceReportOut,
    TaskReportRowOut,
    TaskReportSummaryOut,
    TrendPointOut,
    VerificationOrgBreakdownOut,
    VerificationReportOut,
    VerificationReportRowOut,
    VerificationSummaryOut,
)
from app.services.errors import BadRequestError, ForbiddenError, NotFoundError
from app.services.organization_service import get_accessible_branch_ids

DOCUMENTED_FORMULAS: dict[str, str] = {
    "task_completion_percentage": "ROUND((approved_tasks / total_tasks_in_scope) * 100, 1)",
    "tasks_completed": "COUNT(status IN ('submitted_for_verification', 'approved'))",
    "tasks_overdue": "COUNT(status NOT IN ('approved', 'cancelled') AND (status = 'overdue' OR due_date < CURRENT_DATE))",
    "avg_completion_hours": "AVG((submitted_or_verified_at - COALESCE(started_at, created_at)) in hours) for finished tasks",
    "avg_verification_hours": "AVG((reviewed_at - submitted_at) in hours) for reviewed submissions",
    "repeatedly_rejected_tasks": "COUNT(tasks with >= 2 rejected submissions)",
    "checklist_completion_rate": "ROUND((completed_checklist_items / total_checklist_items) * 100, 1)",
    "missed_checklist_occurrences": "COUNT(checklist_instances where scheduled_date < CURRENT_DATE AND status != 'completed')",
    "avg_fms_completion_hours": "AVG((completed_at - started_at) in hours) for completed flows",
    "overdue_fms_stages": "COUNT(fms_stage_instances where status IN ('pending', 'in_progress') AND due_at < NOW())",
}


def resolve_date_range(
    preset: ReportDatePreset,
    date_from: date | None,
    date_to: date | None,
) -> tuple[date | None, date | None]:
    today = date.today()
    if preset == ReportDatePreset.TODAY:
        return today, today
    if preset == ReportDatePreset.YESTERDAY:
        y = today - timedelta(days=1)
        return y, y
    if preset == ReportDatePreset.THIS_WEEK:
        start = today - timedelta(days=today.weekday())
        return start, today
    if preset == ReportDatePreset.THIS_MONTH:
        return today.replace(day=1), today
    if preset == ReportDatePreset.PREVIOUS_MONTH:
        first_this_month = today.replace(day=1)
        last_prev = first_this_month - timedelta(days=1)
        return last_prev.replace(day=1), last_prev
    if preset == ReportDatePreset.CUSTOM:
        if date_from is None or date_to is None:
            raise BadRequestError("Custom date range requires both date_from and date_to.")
        if date_from > date_to:
            raise BadRequestError("date_from cannot be after date_to.")
        return date_from, date_to
    # ALL or explicit optional bounds
    if date_from is not None and date_to is not None and date_from > date_to:
        raise BadRequestError("date_from cannot be after date_to.")
    return date_from, date_to


def _to_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _hours_between(start_dt: datetime | None, end_dt: datetime | None) -> float | None:
    s = _to_utc(start_dt)
    e = _to_utc(end_dt)
    if s is None or e is None:
        return None
    diff = (e - s).total_seconds() / 3600.0
    if diff < 0:
        return 0.0
    return round(diff, 2)


def _paginate_list(items: list, page: int, page_size: int) -> tuple[list, int, int]:
    total = len(items)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size
    return items[offset : offset + page_size], total, total_pages


def _resolve_scope(
    db: Session,
    actor: User,
    *,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
) -> tuple[set[uuid.UUID] | None, uuid.UUID | None, uuid.UUID | None]:
    """Validate requested filters against actor organization and RBAC permissions."""
    if branch_id is not None:
        branch_obj = db.get(Branch, branch_id)
        if branch_obj is None or branch_obj.organization_id != actor.organization_id:
            raise NotFoundError("Selected branch not found.")
    if department_id is not None:
        dept_obj = db.get(Department, department_id)
        if dept_obj is None or dept_obj.organization_id != actor.organization_id:
            raise NotFoundError("Selected department not found.")
    if employee_id is not None:
        emp_obj = db.get(Employee, employee_id)
        if emp_obj is None or emp_obj.organization_id != actor.organization_id:
            raise NotFoundError("Selected employee not found.")

    role_code = actor.role.code
    allowed_branches = get_accessible_branch_ids(actor)

    if branch_id is not None and allowed_branches is not None and branch_id not in allowed_branches:
        raise ForbiddenError("You are not authorized to run reports for this branch.")

    effective_branches: set[uuid.UUID] | None
    if branch_id is not None:
        effective_branches = {branch_id}
    else:
        effective_branches = allowed_branches

    effective_department_id = department_id
    if role_code == RoleCode.DEPARTMENT_MANAGER.value and actor.employee is not None:
        if department_id is not None and department_id != actor.employee.department_id:
            raise ForbiddenError("Department Managers can only access reports for their department.")
        effective_department_id = actor.employee.department_id

    effective_employee_id = employee_id
    if role_code == RoleCode.EMPLOYEE.value:
        if actor.employee is None:
            raise ForbiddenError("Your account must be linked to an employee profile to view reports.")
        if employee_id is not None and employee_id != actor.employee.id:
            raise ForbiddenError("Employees can only view their own performance and checklist reports.")
        if department_id is not None and department_id != actor.employee.department_id:
            raise ForbiddenError("Employees cannot query department-wide reports.")
        effective_employee_id = actor.employee.id

    return effective_branches, effective_department_id, effective_employee_id


def _build_meta(
    db: Session,
    preset: ReportDatePreset,
    date_from: date | None,
    date_to: date | None,
    branch_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
) -> ScopeMetaOut:
    branch_name = None
    dept_name = None
    if branch_id is not None:
        b = db.get(Branch, branch_id)
        branch_name = b.name if b else None
    if department_id is not None:
        d = db.get(Department, department_id)
        dept_name = d.name if d else None
    return ScopeMetaOut(
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        branch_name=branch_name,
        department_id=department_id,
        department_name=dept_name,
        generated_at=datetime.now(timezone.utc),
    )


def _apply_task_filters(
    stmt,
    *,
    organization_id: uuid.UUID,
    effective_branches: set[uuid.UUID] | None,
    effective_department_id: uuid.UUID | None,
    effective_employee_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
    priority: TaskPriority | None = None,
    status: TaskStatus | None = None,
):
    stmt = stmt.where(Task.organization_id == organization_id, Task.is_archived.is_(False))
    if effective_branches is not None:
        if not effective_branches:
            return None
        stmt = stmt.where(Task.branch_id.in_(effective_branches))
    if effective_department_id is not None:
        stmt = stmt.where(Task.department_id == effective_department_id)
    if effective_employee_id is not None:
        stmt = stmt.where(Task.assigned_employee_id == effective_employee_id)
    if date_from is not None:
        stmt = stmt.where(Task.due_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Task.due_date <= date_to)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority.value)
    if status is not None:
        stmt = stmt.where(Task.status == status.value)
    return stmt


def _task_is_overdue(status: str, due_date_val: date, today: date) -> bool:
    if status in (TaskStatus.APPROVED.value, TaskStatus.CANCELLED.value):
        return False
    return status == TaskStatus.OVERDUE.value or due_date_val < today


def _rejection_counts_by_task(db: Session, task_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not task_ids:
        return {}
    rows = db.execute(
        select(TaskSubmission.task_id, func.count(TaskSubmission.id))
        .where(
            TaskSubmission.task_id.in_(task_ids),
            TaskSubmission.review_status == SubmissionReviewStatus.REJECTED.value,
        )
        .group_by(TaskSubmission.task_id)
    ).all()
    return {tid: int(cnt) for tid, cnt in rows}


def _verification_hours_by_task(db: Session, task_ids: list[uuid.UUID]) -> dict[uuid.UUID, float]:
    if not task_ids:
        return {}
    rows = db.execute(
        select(
            TaskSubmission.task_id,
            TaskSubmission.submitted_at,
            TaskSubmission.reviewed_at,
        ).where(
            TaskSubmission.task_id.in_(task_ids),
            TaskSubmission.reviewed_at.is_not(None),
        )
    ).all()
    durations: dict[uuid.UUID, list[float]] = defaultdict(list)
    for tid, sub_at, rev_at in rows:
        hrs = _hours_between(sub_at, rev_at)
        if hrs is not None:
            durations[tid].append(hrs)
    return {tid: round(sum(vals) / len(vals), 2) for tid, vals in durations.items() if vals}


# --- Module 1: MIS Management Dashboard ---


def get_mis_overview_report(
    db: Session,
    actor: User,
    *,
    preset: ReportDatePreset = ReportDatePreset.THIS_MONTH,
    date_from: date | None = None,
    date_to: date | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
) -> MisOverviewReportOut:
    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    eff_branches, eff_dept, eff_emp = _resolve_scope(
        db, actor, branch_id=branch_id, department_id=department_id
    )
    meta = _build_meta(db, preset, d_from, d_to, branch_id, department_id)
    today = date.today()
    now_utc = datetime.now(timezone.utc)

    # Branch & Active Employee Counts
    b_stmt = select(func.count(Branch.id)).where(
        Branch.organization_id == actor.organization_id,
        Branch.is_active.is_(True),
    )
    if eff_branches is not None:
        b_stmt = b_stmt.where(Branch.id.in_(eff_branches)) if eff_branches else b_stmt.where(False)
    total_branches = int(db.scalar(b_stmt) or 0)

    emp_stmt = select(func.count(Employee.id)).where(
        Employee.organization_id == actor.organization_id,
        Employee.is_active.is_(True),
    )
    if eff_branches is not None:
        emp_stmt = emp_stmt.where(Employee.branch_id.in_(eff_branches)) if eff_branches else emp_stmt.where(False)
    if eff_dept is not None:
        emp_stmt = emp_stmt.where(Employee.department_id == eff_dept)
    if eff_emp is not None:
        emp_stmt = emp_stmt.where(Employee.id == eff_emp)
    total_active_employees = int(db.scalar(emp_stmt) or 0)

    # Task projections via lightweight tuple select
    t_stmt = select(
        Task.id,
        Task.status,
        Task.due_date,
        Task.is_delegated,
        Task.branch_id,
        Task.department_id,
        Task.created_at,
        Task.verified_at,
    )
    t_stmt = _apply_task_filters(
        t_stmt,
        organization_id=actor.organization_id,
        effective_branches=eff_branches,
        effective_department_id=eff_dept,
        effective_employee_id=eff_emp,
        date_from=d_from,
        date_to=d_to,
    )
    task_rows = list(db.execute(t_stmt).all()) if t_stmt is not None else []

    status_counts: dict[str, int] = defaultdict(int)
    overdue_tasks = 0
    delegated_tasks = 0
    daily_created: dict[str, int] = defaultdict(int)
    daily_completed: dict[str, int] = defaultdict(int)
    branch_agg: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    dept_agg: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for tid, st, due_d, is_del, bid, did, created_at, verified_at in task_rows:
        status_counts[st] += 1
        is_ov = _task_is_overdue(st, due_d, today)
        if is_ov:
            overdue_tasks += 1
        if is_del:
            delegated_tasks += 1
        daily_created[due_d.isoformat()] += 1
        if st == TaskStatus.APPROVED.value:
            comp_day = _to_utc(verified_at).date().isoformat() if verified_at else due_d.isoformat()
            daily_completed[comp_day] += 1

        branch_agg[bid]["assigned"] += 1
        if st == TaskStatus.APPROVED.value:
            branch_agg[bid]["completed"] += 1
        if is_ov:
            branch_agg[bid]["overdue"] += 1
        if did is not None:
            dept_agg[did]["assigned"] += 1
            if st == TaskStatus.APPROVED.value:
                dept_agg[did]["completed"] += 1
            if is_ov:
                dept_agg[did]["overdue"] += 1

    # Checklists
    cl_stmt = (
        select(
            ChecklistInstance.scheduled_date,
            func.count(ChecklistInstanceItem.id),
            func.coalesce(
                func.sum(case((ChecklistInstanceItem.is_completed.is_(True), 1), else_=0)),
                0,
            ),
        )
        .join(ChecklistInstanceItem, ChecklistInstanceItem.instance_id == ChecklistInstance.id)
        .where(ChecklistInstance.organization_id == actor.organization_id)
        .group_by(ChecklistInstance.scheduled_date)
        .order_by(ChecklistInstance.scheduled_date.asc())
    )
    if eff_branches is not None:
        cl_stmt = cl_stmt.where(ChecklistInstance.branch_id.in_(eff_branches)) if eff_branches else cl_stmt.where(False)
    if eff_dept is not None:
        cl_stmt = cl_stmt.where(ChecklistInstance.department_id == eff_dept)
    if eff_emp is not None:
        cl_stmt = cl_stmt.where(ChecklistInstance.assigned_employee_id == eff_emp)
    if d_from is not None:
        cl_stmt = cl_stmt.where(ChecklistInstance.scheduled_date >= d_from)
    if d_to is not None:
        cl_stmt = cl_stmt.where(ChecklistInstance.scheduled_date <= d_to)

    cl_rows = db.execute(cl_stmt).all()
    total_cl_items = 0
    done_cl_items = 0
    checklist_trend: list[ChecklistTrendPointOut] = []
    for sched_d, t_cnt, c_cnt in cl_rows:
        ti = int(t_cnt or 0)
        ci = int(c_cnt or 0)
        total_cl_items += ti
        done_cl_items += ci
        checklist_trend.append(
            ChecklistTrendPointOut(
                date=sched_d.isoformat(),
                total_items=ti,
                completed_items=ci,
                completion_rate=round((ci / ti) * 100, 1) if ti else 0.0,
            )
        )
    checklist_rate = round((done_cl_items / total_cl_items) * 100, 1) if total_cl_items else 0.0

    # FMS Flows & Overdue Stages
    active_fms = 0
    completed_fms = 0
    overdue_stages = 0
    fms_status_counts: dict[str, int] = defaultdict(int)

    if actor.role.code != RoleCode.EMPLOYEE.value:
        f_stmt = select(FmsFlowInstance.id, FmsFlowInstance.status).where(
            FmsFlowInstance.organization_id == actor.organization_id
        )
        if eff_branches is not None:
            f_stmt = f_stmt.where(FmsFlowInstance.branch_id.in_(eff_branches)) if eff_branches else f_stmt.where(False)
        if eff_dept is not None:
            f_stmt = f_stmt.where(FmsFlowInstance.department_id == eff_dept)
        if d_from is not None:
            f_stmt = f_stmt.where(FmsFlowInstance.started_at >= datetime.combine(d_from, time.min, timezone.utc))
        if d_to is not None:
            f_stmt = f_stmt.where(FmsFlowInstance.started_at <= datetime.combine(d_to, time.max, timezone.utc))

        flow_rows = db.execute(f_stmt).all()
        flow_ids = [fid for fid, _ in flow_rows]
        for _, fst in flow_rows:
            fms_status_counts[fst] += 1
            if fst == FmsFlowStatus.IN_PROGRESS.value:
                active_fms += 1
            elif fst == FmsFlowStatus.COMPLETED.value:
                completed_fms += 1

        if flow_ids:
            due_rows = db.scalars(
                select(FmsStageInstance.due_at).where(
                    FmsStageInstance.flow_instance_id.in_(flow_ids),
                    FmsStageInstance.status.in_(
                        [FmsStageStatus.PENDING.value, FmsStageStatus.IN_PROGRESS.value]
                    ),
                    FmsStageInstance.due_at.is_not(None),
                )
            ).all()
            overdue_stages = sum(1 for due_at in due_rows if _to_utc(due_at) < now_utc)

    # Branch & Dept comparison names
    branch_map = {
        b.id: b.name
        for b in db.scalars(
            select(Branch).where(Branch.organization_id == actor.organization_id)
        ).all()
    }
    dept_map = {
        d.id: d.name
        for d in db.scalars(
            select(Department).where(Department.organization_id == actor.organization_id)
        ).all()
    }

    branch_comparison = [
        BranchComparisonChartPoint(
            branch_name=branch_map.get(bid, str(bid)),
            assigned_tasks=vals["assigned"],
            completed_tasks=vals["completed"],
            overdue_tasks=vals["overdue"],
        )
        for bid, vals in branch_agg.items()
    ]
    dept_comparison = [
        DepartmentComparisonChartPoint(
            department_name=dept_map.get(did, str(did)),
            assigned_tasks=vals["assigned"],
            completed_tasks=vals["completed"],
            overdue_tasks=vals["overdue"],
        )
        for did, vals in dept_agg.items()
    ]

    all_dates = sorted(set(daily_created.keys()) | set(daily_completed.keys()))[-14:]
    daily_trend = [
        TrendPointOut(
            date=d_str,
            created_count=daily_created.get(d_str, 0),
            completed_count=daily_completed.get(d_str, 0),
        )
        for d_str in all_dates
    ]

    task_dist = [
        ChartPointOut(key=st, label=st.replace("_", " ").title(), count=cnt)
        for st, cnt in status_counts.items()
        if cnt > 0
    ]
    fms_dist = [
        ChartPointOut(key=fst, label=fst.replace("_", " ").title(), count=cnt)
        for fst, cnt in fms_status_counts.items()
        if cnt > 0
    ]

    return MisOverviewReportOut(
        meta=meta,
        total_branches=total_branches,
        total_active_employees=total_active_employees,
        total_tasks=len(task_rows),
        pending_tasks=status_counts.get(TaskStatus.PENDING.value, 0),
        in_progress_tasks=status_counts.get(TaskStatus.IN_PROGRESS.value, 0),
        submitted_tasks=status_counts.get(TaskStatus.SUBMITTED_FOR_VERIFICATION.value, 0),
        approved_tasks=status_counts.get(TaskStatus.APPROVED.value, 0),
        rejected_tasks=status_counts.get(TaskStatus.REJECTED.value, 0),
        overdue_tasks=overdue_tasks,
        delegated_tasks=delegated_tasks,
        checklist_completion_rate=checklist_rate,
        active_fms_flows=active_fms,
        completed_fms_flows=completed_fms,
        overdue_fms_stages=overdue_stages,
        task_status_distribution=task_dist,
        daily_completion_trend=daily_trend,
        fms_status_distribution=fms_dist,
        checklist_completion_trend=checklist_trend,
        branch_comparison=branch_comparison,
        department_comparison=dept_comparison,
        formulas=DOCUMENTED_FORMULAS,
    )


# --- Module 2: Task Performance Report ---


def get_task_performance_report(
    db: Session,
    actor: User,
    *,
    preset: ReportDatePreset = ReportDatePreset.ALL,
    date_from: date | None = None,
    date_to: date | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
    priority: TaskPriority | None = None,
    status: TaskStatus | None = None,
    page: int = 1,
    page_size: int = 20,
) -> TaskPerformanceReportOut:
    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    eff_branches, eff_dept, eff_emp = _resolve_scope(
        db, actor, branch_id=branch_id, department_id=department_id, employee_id=employee_id
    )
    meta = _build_meta(db, preset, d_from, d_to, branch_id, department_id)
    today = date.today()

    stmt = _apply_task_filters(
        select(Task).order_by(Task.due_date.desc(), Task.created_at.desc()),
        organization_id=actor.organization_id,
        effective_branches=eff_branches,
        effective_department_id=eff_dept,
        effective_employee_id=eff_emp,
        date_from=d_from,
        date_to=d_to,
        priority=priority,
        status=status,
    )
    tasks = list(db.scalars(stmt).unique().all()) if stmt is not None else []
    task_ids = [t.id for t in tasks]
    rej_map = _rejection_counts_by_task(db, task_ids)
    ver_hours_map = _verification_hours_by_task(db, task_ids)

    status_counts: dict[str, int] = defaultdict(int)
    daily_created: dict[str, int] = defaultdict(int)
    daily_completed: dict[str, int] = defaultdict(int)
    comp_durations: list[float] = []
    ver_durations: list[float] = []
    rows: list[TaskReportRowOut] = []

    assigned_cnt = 0
    completed_cnt = 0
    approved_cnt = 0
    overdue_cnt = 0
    delegated_cnt = 0
    rep_rejected_cnt = 0

    for t in tasks:
        status_counts[t.status] += 1
        if t.assigned_employee_id is not None:
            assigned_cnt += 1
        if t.status in (TaskStatus.SUBMITTED_FOR_VERIFICATION.value, TaskStatus.APPROVED.value):
            completed_cnt += 1
        if t.status == TaskStatus.APPROVED.value:
            approved_cnt += 1
        is_ov = _task_is_overdue(t.status, t.due_date, today)
        if is_ov:
            overdue_cnt += 1
        if t.is_delegated:
            delegated_cnt += 1

        rej_n = rej_map.get(t.id, 0)
        if rej_n >= 2:
            rep_rejected_cnt += 1

        end_ts = t.submitted_at or t.verified_at
        comp_h = _hours_between(t.started_at or t.created_at, end_ts) if end_ts else None
        if comp_h is not None:
            comp_durations.append(comp_h)

        ver_h = ver_hours_map.get(t.id)
        if ver_h is not None:
            ver_durations.append(ver_h)

        daily_created[t.due_date.isoformat()] += 1
        if t.status == TaskStatus.APPROVED.value:
            comp_d = _to_utc(t.verified_at).date().isoformat() if t.verified_at else t.due_date.isoformat()
            daily_completed[comp_d] += 1

        rows.append(
            TaskReportRowOut(
                task_id=t.id,
                task_code=t.task_code,
                title=t.title,
                branch_name=t.branch.name,
                department_name=t.department.name if t.department else None,
                assigned_employee_name=t.assigned_employee.full_name if t.assigned_employee else None,
                priority=t.priority,
                status=t.status,
                due_date=t.due_date,
                is_delegated=t.is_delegated,
                is_overdue=is_ov,
                rejection_count=rej_n,
                completion_hours=comp_h,
                verification_hours=ver_h,
            )
        )

    summary = TaskReportSummaryOut(
        tasks_created=len(tasks),
        tasks_assigned=assigned_cnt,
        tasks_completed=completed_cnt,
        tasks_approved=approved_cnt,
        tasks_rejected=status_counts.get(TaskStatus.REJECTED.value, 0),
        tasks_pending=status_counts.get(TaskStatus.PENDING.value, 0),
        tasks_in_progress=status_counts.get(TaskStatus.IN_PROGRESS.value, 0),
        tasks_submitted=status_counts.get(TaskStatus.SUBMITTED_FOR_VERIFICATION.value, 0),
        tasks_overdue=overdue_cnt,
        completion_percentage=round((approved_cnt / len(tasks)) * 100, 1) if tasks else 0.0,
        avg_completion_hours=round(sum(comp_durations) / len(comp_durations), 2) if comp_durations else None,
        avg_verification_hours=round(sum(ver_durations) / len(ver_durations), 2) if ver_durations else None,
        repeatedly_rejected_tasks=rep_rejected_cnt,
        delegated_tasks=delegated_cnt,
    )

    page_items, total, total_pages = _paginate_list(rows, page, page_size)
    all_dates = sorted(set(daily_created.keys()) | set(daily_completed.keys()))[-14:]

    return TaskPerformanceReportOut(
        meta=meta,
        summary=summary,
        status_distribution=[
            ChartPointOut(key=st, label=st.replace("_", " ").title(), count=cnt)
            for st, cnt in status_counts.items()
            if cnt > 0
        ],
        daily_completion_trend=[
            TrendPointOut(
                date=d_str,
                created_count=daily_created.get(d_str, 0),
                completed_count=daily_completed.get(d_str, 0),
            )
            for d_str in all_dates
        ],
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        formulas=DOCUMENTED_FORMULAS,
    )


# --- Module 3: Employee Performance Report ---


def get_employee_performance_report(
    db: Session,
    actor: User,
    *,
    preset: ReportDatePreset = ReportDatePreset.ALL,
    date_from: date | None = None,
    date_to: date | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> EmployeePerformanceReportOut:
    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    eff_branches, eff_dept, eff_emp = _resolve_scope(
        db, actor, branch_id=branch_id, department_id=department_id, employee_id=employee_id
    )
    meta = _build_meta(db, preset, d_from, d_to, branch_id, department_id)
    today = date.today()

    emp_stmt = (
        select(Employee)
        .where(
            Employee.organization_id == actor.organization_id,
            Employee.is_active.is_(True),
        )
        .order_by(Employee.full_name.asc())
    )
    if eff_branches is not None:
        emp_stmt = emp_stmt.where(Employee.branch_id.in_(eff_branches)) if eff_branches else emp_stmt.where(False)
    if eff_dept is not None:
        emp_stmt = emp_stmt.where(Employee.department_id == eff_dept)
    if eff_emp is not None:
        emp_stmt = emp_stmt.where(Employee.id == eff_emp)
    employees = list(db.scalars(emp_stmt).unique().all())

    emp_ids = [e.id for e in employees]
    task_map: dict[uuid.UUID, list] = defaultdict(list)
    if emp_ids:
        t_stmt = select(
            Task.assigned_employee_id,
            Task.status,
            Task.due_date,
            Task.started_at,
            Task.created_at,
            Task.submitted_at,
            Task.verified_at,
        ).where(Task.is_archived.is_(False), Task.assigned_employee_id.in_(emp_ids))
        if d_from is not None:
            t_stmt = t_stmt.where(Task.due_date >= d_from)
        if d_to is not None:
            t_stmt = t_stmt.where(Task.due_date <= d_to)
        for row in db.execute(t_stmt).all():
            task_map[row[0]].append(row)

    rows: list[EmployeePerformanceRowOut] = []
    for emp in employees:
        tlist = task_map.get(emp.id, [])
        assigned = len(tlist)
        approved = sum(1 for _, st, *_ in tlist if st == TaskStatus.APPROVED.value)
        completed = sum(
            1
            for _, st, *_ in tlist
            if st in (TaskStatus.SUBMITTED_FOR_VERIFICATION.value, TaskStatus.APPROVED.value)
        )
        rejected = sum(1 for _, st, *_ in tlist if st == TaskStatus.REJECTED.value)
        pending = sum(
            1
            for _, st, *_ in tlist
            if st in (TaskStatus.PENDING.value, TaskStatus.IN_PROGRESS.value)
        )
        overdue = sum(1 for _, st, due_d, *_ in tlist if _task_is_overdue(st, due_d, today))
        durations = [
            _hours_between(started or created, sub or ver)
            for _, _, _, started, created, sub, ver in tlist
            if (sub or ver) is not None
        ]
        valid_d = [d for d in durations if d is not None]
        rows.append(
            EmployeePerformanceRowOut(
                employee_id=emp.id,
                employee_code=emp.employee_code,
                employee_name=emp.full_name,
                branch_name=emp.branch.name,
                department_name=emp.department.name if emp.department else None,
                assigned_tasks=assigned,
                completed_tasks=completed,
                approved_tasks=approved,
                rejected_tasks=rejected,
                pending_tasks=pending,
                overdue_tasks=overdue,
                completion_percentage=round((approved / assigned) * 100, 1) if assigned else 0.0,
                avg_completion_hours=round(sum(valid_d) / len(valid_d), 2) if valid_d else None,
            )
        )

    page_items, total, total_pages = _paginate_list(rows, page, page_size)
    return EmployeePerformanceReportOut(
        meta=meta,
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        formulas=DOCUMENTED_FORMULAS,
    )


# --- Module 4: Branch Performance Report ---


def get_branch_performance_report(
    db: Session,
    actor: User,
    *,
    preset: ReportDatePreset = ReportDatePreset.ALL,
    date_from: date | None = None,
    date_to: date | None = None,
    branch_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> BranchPerformanceReportOut:
    if actor.role.code in (RoleCode.EMPLOYEE.value, RoleCode.DEPARTMENT_MANAGER.value):
        raise ForbiddenError("Only Branch Managers, Admins, and Super Admin can view branch comparison reports.")

    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    eff_branches, _, _ = _resolve_scope(db, actor, branch_id=branch_id)
    meta = _build_meta(db, preset, d_from, d_to, branch_id, None)
    today = date.today()

    b_stmt = (
        select(Branch)
        .where(Branch.organization_id == actor.organization_id, Branch.is_active.is_(True))
        .order_by(Branch.name.asc())
    )
    if eff_branches is not None:
        b_stmt = b_stmt.where(Branch.id.in_(eff_branches)) if eff_branches else b_stmt.where(False)
    branches = list(db.scalars(b_stmt).all())
    branch_ids = [b.id for b in branches]

    emp_counts: dict[uuid.UUID, int] = defaultdict(int)
    task_stats: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    cl_stats: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    fms_stats: dict[uuid.UUID, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    if branch_ids:
        for bid, cnt in db.execute(
            select(Employee.branch_id, func.count(Employee.id))
            .where(Employee.is_active.is_(True), Employee.branch_id.in_(branch_ids))
            .group_by(Employee.branch_id)
        ).all():
            emp_counts[bid] = int(cnt)

        t_stmt = select(Task.branch_id, Task.status, Task.due_date).where(
            Task.is_archived.is_(False), Task.branch_id.in_(branch_ids)
        )
        if d_from is not None:
            t_stmt = t_stmt.where(Task.due_date >= d_from)
        if d_to is not None:
            t_stmt = t_stmt.where(Task.due_date <= d_to)
        for bid, st, due_d in db.execute(t_stmt).all():
            task_stats[bid]["assigned"] += 1
            if st == TaskStatus.APPROVED.value:
                task_stats[bid]["completed"] += 1
            elif st in (TaskStatus.PENDING.value, TaskStatus.IN_PROGRESS.value):
                task_stats[bid]["pending"] += 1
            if _task_is_overdue(st, due_d, today):
                task_stats[bid]["overdue"] += 1

        cl_stmt = (
            select(
                ChecklistInstance.branch_id,
                func.count(ChecklistInstanceItem.id),
                func.coalesce(
                    func.sum(case((ChecklistInstanceItem.is_completed.is_(True), 1), else_=0)),
                    0,
                ),
            )
            .join(ChecklistInstanceItem, ChecklistInstanceItem.instance_id == ChecklistInstance.id)
            .where(ChecklistInstance.branch_id.in_(branch_ids))
            .group_by(ChecklistInstance.branch_id)
        )
        if d_from is not None:
            cl_stmt = cl_stmt.where(ChecklistInstance.scheduled_date >= d_from)
        if d_to is not None:
            cl_stmt = cl_stmt.where(ChecklistInstance.scheduled_date <= d_to)
        for bid, tot_i, done_i in db.execute(cl_stmt).all():
            cl_stats[bid]["total"] = int(tot_i or 0)
            cl_stats[bid]["done"] = int(done_i or 0)

        f_stmt = select(FmsFlowInstance.branch_id, FmsFlowInstance.status).where(
            FmsFlowInstance.branch_id.in_(branch_ids)
        )
        if d_from is not None:
            f_stmt = f_stmt.where(FmsFlowInstance.started_at >= datetime.combine(d_from, time.min, timezone.utc))
        if d_to is not None:
            f_stmt = f_stmt.where(FmsFlowInstance.started_at <= datetime.combine(d_to, time.max, timezone.utc))
        for bid, fst in db.execute(f_stmt).all():
            if fst == FmsFlowStatus.IN_PROGRESS.value:
                fms_stats[bid]["active"] += 1
            elif fst == FmsFlowStatus.COMPLETED.value:
                fms_stats[bid]["completed"] += 1

    rows: list[BranchPerformanceRowOut] = []
    for b in branches:
        tot_cl = cl_stats[b.id]["total"]
        done_cl = cl_stats[b.id]["done"]
        rows.append(
            BranchPerformanceRowOut(
                branch_id=b.id,
                branch_code=b.code,
                branch_name=b.name,
                total_employees=emp_counts.get(b.id, 0),
                total_assigned_tasks=task_stats[b.id]["assigned"],
                completed_tasks=task_stats[b.id]["completed"],
                pending_tasks=task_stats[b.id]["pending"],
                overdue_tasks=task_stats[b.id]["overdue"],
                checklist_completion_rate=round((done_cl / tot_cl) * 100, 1) if tot_cl else 0.0,
                active_fms_flows=fms_stats[b.id]["active"],
                completed_fms_flows=fms_stats[b.id]["completed"],
            )
        )

    page_items, total, total_pages = _paginate_list(rows, page, page_size)
    return BranchPerformanceReportOut(
        meta=meta,
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        formulas=DOCUMENTED_FORMULAS,
    )


# --- Module 5: Department Performance Report ---


def get_department_performance_report(
    db: Session,
    actor: User,
    *,
    preset: ReportDatePreset = ReportDatePreset.ALL,
    date_from: date | None = None,
    date_to: date | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> DepartmentPerformanceReportOut:
    if actor.role.code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees cannot access organization department reports.")

    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    eff_branches, eff_dept, _ = _resolve_scope(
        db, actor, branch_id=branch_id, department_id=department_id
    )
    meta = _build_meta(db, preset, d_from, d_to, branch_id, department_id)
    today = date.today()

    d_stmt = (
        select(Department)
        .where(
            Department.organization_id == actor.organization_id,
            Department.is_active.is_(True),
        )
        .order_by(Department.name.asc())
    )
    if eff_dept is not None:
        d_stmt = d_stmt.where(Department.id == eff_dept)
    depts = list(db.scalars(d_stmt).all())
    dept_ids = [d.id for d in depts]

    emp_counts: dict[uuid.UUID, int] = defaultdict(int)
    task_map: dict[uuid.UUID, list] = defaultdict(list)

    if dept_ids:
        emp_q = (
            select(Employee.department_id, func.count(Employee.id))
            .where(
                Employee.organization_id == actor.organization_id,
                Employee.is_active.is_(True),
                Employee.department_id.in_(dept_ids),
            )
            .group_by(Employee.department_id)
        )
        if eff_branches is not None:
            emp_q = emp_q.where(Employee.branch_id.in_(eff_branches)) if eff_branches else emp_q.where(False)
        for did, cnt in db.execute(emp_q).all():
            emp_counts[did] = int(cnt)

        t_stmt = select(
            Task.department_id,
            Task.status,
            Task.due_date,
            Task.started_at,
            Task.created_at,
            Task.submitted_at,
            Task.verified_at,
        ).where(
            Task.organization_id == actor.organization_id,
            Task.is_archived.is_(False),
            Task.department_id.in_(dept_ids),
        )
        if eff_branches is not None:
            t_stmt = t_stmt.where(Task.branch_id.in_(eff_branches)) if eff_branches else t_stmt.where(False)
        if d_from is not None:
            t_stmt = t_stmt.where(Task.due_date >= d_from)
        if d_to is not None:
            t_stmt = t_stmt.where(Task.due_date <= d_to)
        for row in db.execute(t_stmt).all():
            task_map[row[0]].append(row)

    rows: list[DepartmentPerformanceRowOut] = []
    for dept in depts:
        tlist = task_map.get(dept.id, [])
        assigned = len(tlist)
        approved = sum(1 for _, st, *_ in tlist if st == TaskStatus.APPROVED.value)
        completed = sum(
            1
            for _, st, *_ in tlist
            if st in (TaskStatus.SUBMITTED_FOR_VERIFICATION.value, TaskStatus.APPROVED.value)
        )
        rejected = sum(1 for _, st, *_ in tlist if st == TaskStatus.REJECTED.value)
        pending = sum(
            1
            for _, st, *_ in tlist
            if st in (TaskStatus.PENDING.value, TaskStatus.IN_PROGRESS.value)
        )
        overdue = sum(1 for _, st, due_d, *_ in tlist if _task_is_overdue(st, due_d, today))
        durations = [
            _hours_between(started or created, sub or ver)
            for _, _, _, started, created, sub, ver in tlist
            if (sub or ver) is not None
        ]
        valid_d = [d for d in durations if d is not None]

        rows.append(
            DepartmentPerformanceRowOut(
                department_id=dept.id,
                department_code=dept.code,
                department_name=dept.name,
                employee_count=emp_counts.get(dept.id, 0),
                assigned_tasks=assigned,
                completed_tasks=completed,
                approved_tasks=approved,
                rejected_tasks=rejected,
                pending_tasks=pending,
                overdue_tasks=overdue,
                avg_completion_hours=round(sum(valid_d) / len(valid_d), 2) if valid_d else None,
            )
        )

    page_items, total, total_pages = _paginate_list(rows, page, page_size)
    return DepartmentPerformanceReportOut(
        meta=meta,
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        formulas=DOCUMENTED_FORMULAS,
    )


# --- Module 6: Daily Checklist Reports ---


def get_checklist_report(
    db: Session,
    actor: User,
    *,
    preset: ReportDatePreset = ReportDatePreset.ALL,
    date_from: date | None = None,
    date_to: date | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> ChecklistReportOut:
    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    eff_branches, eff_dept, eff_emp = _resolve_scope(
        db, actor, branch_id=branch_id, department_id=department_id, employee_id=employee_id
    )
    meta = _build_meta(db, preset, d_from, d_to, branch_id, department_id)
    today = date.today()

    stmt = (
        select(ChecklistInstance)
        .where(ChecklistInstance.organization_id == actor.organization_id)
        .order_by(ChecklistInstance.scheduled_date.desc())
    )
    if eff_branches is not None:
        stmt = stmt.where(ChecklistInstance.branch_id.in_(eff_branches)) if eff_branches else stmt.where(False)
    if eff_dept is not None:
        stmt = stmt.where(ChecklistInstance.department_id == eff_dept)
    if eff_emp is not None:
        stmt = stmt.where(ChecklistInstance.assigned_employee_id == eff_emp)
    if d_from is not None:
        stmt = stmt.where(ChecklistInstance.scheduled_date >= d_from)
    if d_to is not None:
        stmt = stmt.where(ChecklistInstance.scheduled_date <= d_to)

    instances = list(db.scalars(stmt).unique().all())

    completed_inst = 0
    in_prog_inst = 0
    pending_inst = 0
    missed_cnt = 0
    tot_items = 0
    done_items = 0

    by_branch: dict[str, dict[str, int | str]] = defaultdict(lambda: defaultdict(int))
    by_dept: dict[str, dict[str, int | str]] = defaultdict(lambda: defaultdict(int))
    by_emp: dict[str, dict[str, int | str]] = defaultdict(lambda: defaultdict(int))
    trend_map: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    rows: list[ChecklistReportRowOut] = []

    for inst in instances:
        t_cnt = len(inst.items)
        c_cnt = sum(1 for item in inst.items if item.is_completed)
        p_cnt = t_cnt - c_cnt
        tot_items += t_cnt
        done_items += c_cnt
        is_missed = inst.scheduled_date < today and inst.status != ChecklistInstanceStatus.COMPLETED.value

        if inst.status == ChecklistInstanceStatus.COMPLETED.value:
            completed_inst += 1
        elif inst.status == ChecklistInstanceStatus.IN_PROGRESS.value:
            in_prog_inst += 1
        else:
            pending_inst += 1
        if is_missed:
            missed_cnt += 1

        trend_map[inst.scheduled_date.isoformat()]["total"] += t_cnt
        trend_map[inst.scheduled_date.isoformat()]["done"] += c_cnt

        def _acc(bucket: dict, key: str, label: str):
            bucket[key]["label"] = label
            bucket[key]["instances"] = int(bucket[key]["instances"]) + 1
            bucket[key]["completed_instances"] = int(bucket[key]["completed_instances"]) + (
                1 if inst.status == ChecklistInstanceStatus.COMPLETED.value else 0
            )
            bucket[key]["missed"] = int(bucket[key]["missed"]) + (1 if is_missed else 0)
            bucket[key]["total_items"] = int(bucket[key]["total_items"]) + t_cnt
            bucket[key]["completed_items"] = int(bucket[key]["completed_items"]) + c_cnt

        _acc(by_branch, str(inst.branch_id), inst.branch.name)
        if inst.department is not None:
            _acc(by_dept, str(inst.department_id), inst.department.name)
        if inst.assigned_employee is not None:
            _acc(by_emp, str(inst.assigned_employee_id), inst.assigned_employee.full_name)

        rows.append(
            ChecklistReportRowOut(
                instance_id=inst.id,
                template_code=inst.template.code,
                template_title=inst.template.title,
                branch_name=inst.branch.name,
                department_name=inst.department.name if inst.department else None,
                assigned_employee_name=inst.assigned_employee.full_name if inst.assigned_employee else None,
                scheduled_date=inst.scheduled_date,
                status=inst.status,
                total_items=t_cnt,
                completed_items=c_cnt,
                pending_items=p_cnt,
                completion_rate=round((c_cnt / t_cnt) * 100, 1) if t_cnt else 0.0,
                is_missed=is_missed,
            )
        )

    def _to_metrics(bucket: dict) -> list[ChecklistGroupMetricOut]:
        out: list[ChecklistGroupMetricOut] = []
        for gid, vals in bucket.items():
            ti = int(vals["total_items"])
            ci = int(vals["completed_items"])
            out.append(
                ChecklistGroupMetricOut(
                    group_id=gid,
                    group_name=str(vals["label"]),
                    instances=int(vals["instances"]),
                    completed_instances=int(vals["completed_instances"]),
                    missed_occurrences=int(vals["missed"]),
                    total_items=ti,
                    completed_items=ci,
                    pending_items=ti - ci,
                    completion_rate=round((ci / ti) * 100, 1) if ti else 0.0,
                )
            )
        return out

    daily_trend = [
        ChecklistTrendPointOut(
            date=d_str,
            total_items=vals["total"],
            completed_items=vals["done"],
            completion_rate=round((vals["done"] / vals["total"]) * 100, 1) if vals["total"] else 0.0,
        )
        for d_str, vals in sorted(trend_map.items())
    ]

    page_items, total, total_pages = _paginate_list(rows, page, page_size)
    return ChecklistReportOut(
        meta=meta,
        summary=ChecklistSummaryOut(
            total_instances=len(instances),
            completed_instances=completed_inst,
            in_progress_instances=in_prog_inst,
            pending_instances=pending_inst,
            missed_occurrences=missed_cnt,
            total_items=tot_items,
            completed_items=done_items,
            pending_items=tot_items - done_items,
            completion_rate=round((done_items / tot_items) * 100, 1) if tot_items else 0.0,
        ),
        by_branch=_to_metrics(by_branch),
        by_department=_to_metrics(by_dept),
        by_employee=_to_metrics(by_emp),
        daily_trend=daily_trend,
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        formulas=DOCUMENTED_FORMULAS,
    )


# --- Module 7: Verification Reports ---


def get_verification_report(
    db: Session,
    actor: User,
    *,
    preset: ReportDatePreset = ReportDatePreset.ALL,
    date_from: date | None = None,
    date_to: date | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> VerificationReportOut:
    if actor.role.code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees are not authorized to access verification MIS reports.")

    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    eff_branches, eff_dept, _ = _resolve_scope(
        db, actor, branch_id=branch_id, department_id=department_id, employee_id=employee_id
    )
    meta = _build_meta(db, preset, d_from, d_to, branch_id, department_id)

    stmt = (
        select(TaskSubmission)
        .join(Task, TaskSubmission.task_id == Task.id)
        .where(Task.organization_id == actor.organization_id)
        .order_by(TaskSubmission.submitted_at.desc())
    )
    if eff_branches is not None:
        stmt = stmt.where(Task.branch_id.in_(eff_branches)) if eff_branches else stmt.where(False)
    if eff_dept is not None:
        stmt = stmt.where(Task.department_id == eff_dept)
    if employee_id is not None:
        stmt = stmt.where(
            or_(
                TaskSubmission.submitted_by_employee_id == employee_id,
                Task.assigned_employee_id == employee_id,
            )
        )
    if d_from is not None:
        stmt = stmt.where(TaskSubmission.submitted_at >= datetime.combine(d_from, time.min, timezone.utc))
    if d_to is not None:
        stmt = stmt.where(TaskSubmission.submitted_at <= datetime.combine(d_to, time.max, timezone.utc))

    submissions = list(db.scalars(stmt).unique().all())

    waiting_cnt = 0
    approved_cnt = 0
    rejected_cnt = 0
    ver_durations: list[float] = []
    task_rej_counts: dict[uuid.UUID, int] = defaultdict(int)
    reviewer_stats: dict[str, dict] = defaultdict(
        lambda: {"name": "", "approved": 0, "rejected": 0, "durations": []}
    )
    org_stats: dict[tuple[str, str | None], dict] = defaultdict(
        lambda: {"pending": 0, "approved": 0, "rejected": 0, "durations": []}
    )
    rows: list[VerificationReportRowOut] = []

    for sub in submissions:
        task = sub.task
        ver_h = _hours_between(sub.submitted_at, sub.reviewed_at) if sub.reviewed_at else None
        if ver_h is not None:
            ver_durations.append(ver_h)

        org_key = (task.branch.name, task.department.name if task.department else None)
        if sub.review_status == SubmissionReviewStatus.PENDING_REVIEW.value:
            waiting_cnt += 1
            org_stats[org_key]["pending"] += 1
        elif sub.review_status == SubmissionReviewStatus.APPROVED.value:
            approved_cnt += 1
            org_stats[org_key]["approved"] += 1
        elif sub.review_status == SubmissionReviewStatus.REJECTED.value:
            rejected_cnt += 1
            org_stats[org_key]["rejected"] += 1
            task_rej_counts[task.id] += 1

        if ver_h is not None:
            org_stats[org_key]["durations"].append(ver_h)

        if sub.reviewed_by_user is not None:
            rid = str(sub.reviewed_by_user.id)
            reviewer_stats[rid]["name"] = sub.reviewed_by_user.full_name
            if sub.review_status == SubmissionReviewStatus.APPROVED.value:
                reviewer_stats[rid]["approved"] += 1
            elif sub.review_status == SubmissionReviewStatus.REJECTED.value:
                reviewer_stats[rid]["rejected"] += 1
            if ver_h is not None:
                reviewer_stats[rid]["durations"].append(ver_h)

        emp_name = (
            sub.submitted_by_employee.full_name
            if sub.submitted_by_employee
            else (task.assigned_employee.full_name if task.assigned_employee else None)
        )
        rows.append(
            VerificationReportRowOut(
                submission_id=sub.id,
                task_code=task.task_code,
                task_title=task.title,
                submission_number=sub.submission_number,
                branch_name=task.branch.name,
                department_name=task.department.name if task.department else None,
                employee_name=emp_name,
                reviewer_name=sub.reviewed_by_user.full_name if sub.reviewed_by_user else None,
                review_status=sub.review_status,
                submitted_at=sub.submitted_at,
                reviewed_at=sub.reviewed_at,
                verification_hours=ver_h,
            )
        )

    reviewer_activity = [
        ReviewerActivityOut(
            reviewer_id=rid,
            reviewer_name=vals["name"],
            approved_count=vals["approved"],
            rejected_count=vals["rejected"],
            total_reviewed=vals["approved"] + vals["rejected"],
            avg_verification_hours=(
                round(sum(vals["durations"]) / len(vals["durations"]), 2)
                if vals["durations"]
                else None
            ),
        )
        for rid, vals in reviewer_stats.items()
    ]

    org_breakdown = [
        VerificationOrgBreakdownOut(
            branch_name=b_name,
            department_name=d_name,
            pending_review=vals["pending"],
            approved_count=vals["approved"],
            rejected_count=vals["rejected"],
            avg_verification_hours=(
                round(sum(vals["durations"]) / len(vals["durations"]), 2)
                if vals["durations"]
                else None
            ),
        )
        for (b_name, d_name), vals in sorted(org_stats.items())
    ]

    page_items, total, total_pages = _paginate_list(rows, page, page_size)
    return VerificationReportOut(
        meta=meta,
        summary=VerificationSummaryOut(
            waiting_for_verification=waiting_cnt,
            approved_submissions=approved_cnt,
            rejected_submissions=rejected_cnt,
            avg_verification_hours=(
                round(sum(ver_durations) / len(ver_durations), 2) if ver_durations else None
            ),
            repeated_rejection_tasks=sum(1 for c in task_rej_counts.values() if c >= 2),
        ),
        reviewer_activity=reviewer_activity,
        by_branch_department=org_breakdown,
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        formulas=DOCUMENTED_FORMULAS,
    )


# --- Module 8: FMS Reports ---


def get_fms_report(
    db: Session,
    actor: User,
    *,
    preset: ReportDatePreset = ReportDatePreset.ALL,
    date_from: date | None = None,
    date_to: date | None = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> FmsReportOut:
    if actor.role.code == RoleCode.EMPLOYEE.value:
        raise ForbiddenError("Employees are not authorized to access FMS MIS reports.")

    d_from, d_to = resolve_date_range(preset, date_from, date_to)
    eff_branches, eff_dept, _ = _resolve_scope(
        db, actor, branch_id=branch_id, department_id=department_id
    )
    meta = _build_meta(db, preset, d_from, d_to, branch_id, department_id)
    now_utc = datetime.now(timezone.utc)

    stmt = (
        select(FmsFlowInstance)
        .where(FmsFlowInstance.organization_id == actor.organization_id)
        .order_by(FmsFlowInstance.started_at.desc())
    )
    if eff_branches is not None:
        stmt = stmt.where(FmsFlowInstance.branch_id.in_(eff_branches)) if eff_branches else stmt.where(False)
    if eff_dept is not None:
        stmt = stmt.where(FmsFlowInstance.department_id == eff_dept)
    if d_from is not None:
        stmt = stmt.where(FmsFlowInstance.started_at >= datetime.combine(d_from, time.min, timezone.utc))
    if d_to is not None:
        stmt = stmt.where(FmsFlowInstance.started_at <= datetime.combine(d_to, time.max, timezone.utc))

    flows = list(db.scalars(stmt).unique().all())

    status_counts: dict[str, int] = defaultdict(int)
    overdue_flows = 0
    overdue_stages = 0
    flow_durations: list[float] = []
    stage_agg: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    branch_agg: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    tmpl_agg: dict[tuple[str, str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    rows: list[FmsReportRowOut] = []

    for flow in flows:
        status_counts[flow.status] += 1
        comp_h = _hours_between(flow.started_at, flow.completed_at) if flow.completed_at else None
        if flow.status == FmsFlowStatus.COMPLETED.value and comp_h is not None:
            flow_durations.append(comp_h)

        flow_has_overdue = False
        done_stages = 0
        for st in flow.stages:
            is_st_done = st.status in (FmsStageStatus.COMPLETED.value, FmsStageStatus.SKIPPED.value)
            if is_st_done:
                done_stages += 1
                stage_agg[st.name]["completed"] += 1
            else:
                stage_agg[st.name]["pending"] += 1
                if (
                    flow.status == FmsFlowStatus.IN_PROGRESS.value
                    and st.due_at is not None
                    and _to_utc(st.due_at) < now_utc
                ):
                    flow_has_overdue = True
                    overdue_stages += 1
                    stage_agg[st.name]["overdue"] += 1

        if flow_has_overdue:
            overdue_flows += 1

        b_name = flow.branch.name
        branch_agg[b_name]["total"] += 1
        if flow.status == FmsFlowStatus.IN_PROGRESS.value:
            branch_agg[b_name]["active"] += 1
        elif flow.status == FmsFlowStatus.COMPLETED.value:
            branch_agg[b_name]["completed"] += 1
        if flow_has_overdue:
            branch_agg[b_name]["overdue"] += 1

        t_key = (flow.template.code, flow.template.name, flow.template.category)
        tmpl_agg[t_key]["total"] += 1
        if flow.status == FmsFlowStatus.COMPLETED.value:
            tmpl_agg[t_key]["completed"] += 1

        rows.append(
            FmsReportRowOut(
                flow_id=flow.id,
                flow_number=flow.flow_number,
                title=flow.title,
                template_name=flow.template.name,
                category=flow.template.category,
                branch_name=b_name,
                department_name=flow.department.name if flow.department else None,
                status=flow.status,
                current_stage_order=flow.current_stage_order,
                total_stages=len(flow.stages),
                completed_stages=done_stages,
                has_overdue_stage=flow_has_overdue,
                started_at=flow.started_at,
                completed_at=flow.completed_at,
                completion_hours=comp_h,
            )
        )

    page_items, total, total_pages = _paginate_list(rows, page, page_size)
    return FmsReportOut(
        meta=meta,
        summary=FmsReportSummaryOut(
            total_flows=len(flows),
            active_flows=status_counts.get(FmsFlowStatus.IN_PROGRESS.value, 0),
            completed_flows=status_counts.get(FmsFlowStatus.COMPLETED.value, 0),
            on_hold_flows=status_counts.get(FmsFlowStatus.ON_HOLD.value, 0),
            cancelled_flows=status_counts.get(FmsFlowStatus.CANCELLED.value, 0),
            overdue_flows=overdue_flows,
            overdue_stages=overdue_stages,
            avg_flow_completion_hours=(
                round(sum(flow_durations) / len(flow_durations), 2) if flow_durations else None
            ),
        ),
        status_distribution=[
            ChartPointOut(key=st, label=st.replace("_", " ").title(), count=cnt)
            for st, cnt in status_counts.items()
            if cnt > 0
        ],
        stage_summary=[
            FmsStageBreakdownOut(
                stage_name=name,
                completed_count=vals["completed"],
                pending_count=vals["pending"],
                overdue_count=vals["overdue"],
            )
            for name, vals in stage_agg.items()
        ],
        by_branch=[
            FmsBranchBreakdownOut(
                branch_name=b_name,
                total_flows=vals["total"],
                active_flows=vals["active"],
                completed_flows=vals["completed"],
                overdue_flows=vals["overdue"],
            )
            for b_name, vals in branch_agg.items()
        ],
        by_template=[
            FmsTemplateUsageOut(
                template_code=code,
                template_name=name,
                category=cat,
                total_flows=vals["total"],
                completed_flows=vals["completed"],
            )
            for (code, name, cat), vals in tmpl_agg.items()
        ],
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        formulas=DOCUMENTED_FORMULAS,
    )
