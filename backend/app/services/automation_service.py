from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import zlib

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.automation import (
    AutomationJob,
    AutomationJobKey,
    AutomationJobRun,
    EscalationEvent,
    EscalationRule,
    EscalationTriggerType,
    NotificationCategory,
    NotificationType,
    ReminderDeliveryLog,
)
from app.models.branch import Branch
from app.models.department import Department
from app.models.checklist import (
    ChecklistInstance,
    ChecklistInstanceItem,
    ChecklistInstanceStatus,
    ChecklistTemplate,
)
from app.models.fms import FmsFlowInstance, FmsFlowStatus, FmsStageInstance, FmsStageStatus
from app.models.role import RoleCode
from app.models.task import (
    AssignmentType,
    Task,
    TaskActivityType,
    TaskRecurrenceRule,
    TaskStatus,
)
from app.models.user import User
from app.schemas.automation import (
    AutomationJobUpdate,
    EscalationRuleCreate,
    EscalationRuleUpdate,
)
from app.services import audit_service, notification_service
from app.services.errors import BadRequestError, ConflictError, NotFoundError
from app.services.organization_service import get_accessible_branch_ids
from app.services.pagination import paginate_select
from app.services.task_service import (
    _generate_task_code,
    _matches_rule_on_date,
    log_task_activity,
    record_assignment,
)


def _get_zone(tz_name: str | None, fallback: str = "Asia/Kolkata") -> ZoneInfo:
    name = (tz_name or fallback).strip() or "Asia/Kolkata"
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        return ZoneInfo("Asia/Kolkata")


def _to_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def compute_next_run_at(job: AutomationJob, from_utc: datetime | None = None) -> datetime:
    now_utc = from_utc or datetime.now(timezone.utc)
    if job.run_at_time is not None:
        tz = _get_zone(job.timezone_name)
        now_local = now_utc.astimezone(tz)
        candidate_local = datetime.combine(now_local.date(), job.run_at_time, tzinfo=tz)
        if candidate_local <= now_local:
            candidate_local = datetime.combine(
                now_local.date() + timedelta(days=1), job.run_at_time, tzinfo=tz
            )
        return candidate_local.astimezone(timezone.utc)
    return now_utc + timedelta(minutes=max(1, job.interval_minutes))


def _try_acquire_pg_lock(db: Session, job_key: str) -> int | None:
    if db.bind is None or db.bind.dialect.name != "postgresql":
        return 0
    lock_id = zlib.crc32(f"dj_ops_job:{job_key}".encode("utf-8")) & 0x7FFFFFFF
    acquired = db.scalar(text("SELECT pg_try_advisory_lock(:lid)"), {"lid": lock_id})
    return lock_id if acquired else None


def _release_pg_lock(db: Session, lock_id: int | None) -> None:
    if lock_id is None or lock_id == 0:
        return
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_unlock(:lid)"), {"lid": lock_id})


def _record_reminder_once(
    db: Session,
    *,
    event_key: str,
    entity_type: str,
    entity_id: uuid.UUID,
    recipient_user_id: uuid.UUID,
    reminder_kind: str,
) -> bool:
    existing = db.scalar(
        select(ReminderDeliveryLog).where(ReminderDeliveryLog.event_key == event_key)
    )
    if existing is not None:
        return False
    db.add(
        ReminderDeliveryLog(
            event_key=event_key,
            entity_type=entity_type,
            entity_id=entity_id,
            recipient_user_id=recipient_user_id,
            reminder_kind=reminder_kind,
        )
    )
    db.flush()
    return True


# --- Job 1: Automatic Recurring Task Generation ---


def _execute_task_recurrence_job(
    db: Session, job: AutomationJob, settings: Settings
) -> tuple[int, int, str]:
    tz = _get_zone(job.timezone_name, settings.business_timezone)
    today_biz = datetime.now(timezone.utc).astimezone(tz).date()
    lookahead = max(0, min(7, int((job.config_json or {}).get("lookahead_days", 0))))

    rules = list(
        db.scalars(
            select(TaskRecurrenceRule).where(
                TaskRecurrenceRule.is_active.is_(True),
                TaskRecurrenceRule.start_date <= today_biz + timedelta(days=lookahead),
            )
        )
        .unique()
        .all()
    )

    created_count = 0
    notif_count = 0
    failures = 0

    for rule in rules:
        cursor = today_biz
        end_cursor = today_biz + timedelta(days=lookahead)
        while cursor <= end_cursor:
            if _matches_rule_on_date(rule, cursor):
                existing = db.scalar(
                    select(Task.id).where(
                        Task.recurrence_rule_id == rule.id,
                        Task.occurrence_date == cursor,
                    )
                )
                if existing is None:
                    try:
                        with db.begin_nested():
                            task = Task(
                                organization_id=rule.organization_id,
                                task_code=_generate_task_code(),
                                title=rule.title,
                                description=rule.description,
                                branch_id=rule.branch_id,
                                department_id=rule.department_id,
                                assigned_employee_id=rule.assigned_employee_id,
                                session_id=rule.session_id,
                                recurrence_rule_id=rule.id,
                                occurrence_date=cursor,
                                priority=rule.priority,
                                status=TaskStatus.PENDING.value,
                                start_date=cursor,
                                due_date=cursor,
                                due_time=rule.due_time,
                                created_by_user_id=rule.created_by_user_id,
                            )
                            db.add(task)
                            db.flush()
                            log_task_activity(
                                db,
                                task.id,
                                TaskActivityType.TASK_CREATED,
                                f"Automatically generated for {cursor} from recurrence rule '{rule.title}'.",
                                None,
                            )
                            if rule.assigned_employee_id is not None:
                                record_assignment(
                                    db,
                                    task,
                                    rule.assigned_employee_id,
                                    rule.created_by_user_id,
                                    "Automated recurrence schedule",
                                    assignment_type=AssignmentType.ASSIGNED,
                                )
                                rec_uid = notification_service.resolve_user_id_for_employee(
                                    db, rule.assigned_employee_id
                                )
                                if rec_uid is not None:
                                    n = notification_service.notify_user(
                                        db,
                                        recipient_user_id=rec_uid,
                                        notification_type=NotificationType.TASK_ASSIGNED,
                                        category=NotificationCategory.TASKS,
                                        title=f"New Scheduled Task: {task.title}",
                                        message=f"Task {task.task_code} has been automatically scheduled for {cursor}.",
                                        entity_type="task",
                                        entity_id=task.id,
                                        settings=settings,
                                        email_template_key="task_assigned",
                                        email_dedupe_key=f"email:task_assigned:{task.id}:{rec_uid}",
                                    )
                                    if n is not None:
                                        notif_count += 1
                            created_count += 1
                    except IntegrityError:
                        # Duplicate occurrence guard
                        pass
                    except Exception:
                        failures += 1
            cursor += timedelta(days=1)

    return created_count, notif_count, (
        f"Generated {created_count} recurring tasks ({failures} failed) for {today_biz}."
    )


# --- Job 2: Automatic Daily Checklist Generation ---


def _execute_checklist_generation_job(
    db: Session, job: AutomationJob, settings: Settings
) -> tuple[int, int, str]:
    tz = _get_zone(job.timezone_name, settings.business_timezone)
    today_biz = datetime.now(timezone.utc).astimezone(tz).date()

    templates = list(
        db.scalars(
            select(ChecklistTemplate).where(ChecklistTemplate.is_active.is_(True))
        )
        .unique()
        .all()
    )
    active_branches = list(
        db.scalars(select(Branch).where(Branch.is_active.is_(True))).all()
    )
    branch_map = {b.id: b for b in active_branches}

    generated = 0
    failures = 0

    for tmpl in templates:
        active_items = [i for i in tmpl.items if i.is_active]
        if not active_items:
            continue

        if tmpl.branch_id is not None:
            target_branches = [
                branch_map[tmpl.branch_id]
            ] if (tmpl.branch_id in branch_map and branch_map[tmpl.branch_id].organization_id == tmpl.organization_id) else []
        else:
            target_branches = [b for b in active_branches if b.organization_id == tmpl.organization_id]

        for branch in target_branches:
            exists = db.scalar(
                select(ChecklistInstance.id).where(
                    ChecklistInstance.template_id == tmpl.id,
                    ChecklistInstance.branch_id == branch.id,
                    ChecklistInstance.scheduled_date == today_biz,
                )
            )
            if exists is not None:
                continue
            try:
                with db.begin_nested():
                    inst = ChecklistInstance(
                        organization_id=tmpl.organization_id,
                        template_id=tmpl.id,
                        branch_id=branch.id,
                        department_id=tmpl.department_id,
                        session_id=tmpl.session_id,
                        scheduled_date=today_biz,
                        status=ChecklistInstanceStatus.PENDING.value,
                        generated_by_user_id=tmpl.created_by_user_id,
                    )
                    db.add(inst)
                    db.flush()
                    for tmpl_item in active_items:
                        db.add(
                            ChecklistInstanceItem(
                                instance_id=inst.id,
                                template_item_id=tmpl_item.id,
                                title=tmpl_item.title,
                                description=tmpl_item.description,
                                sort_order=tmpl_item.sort_order,
                                is_required=tmpl_item.is_required,
                                is_completed=False,
                            )
                        )
                    generated += 1
            except IntegrityError:
                pass
            except Exception:
                failures += 1

    return generated, 0, f"Generated {generated} daily checklists ({failures} failed) for {today_biz}."


# --- Job 3: Deadline & Overdue Reminders ---


def _execute_deadline_reminders_job(
    db: Session, job: AutomationJob, settings: Settings
) -> tuple[int, int, str]:
    tz = _get_zone(job.timezone_name, settings.business_timezone)
    now_utc = datetime.now(timezone.utc)
    now_biz = now_utc.astimezone(tz)
    today_biz = now_biz.date()
    cfg = job.config_json or {}
    hours_list = sorted(
        {int(h) for h in cfg.get("reminder_hours_before", [24, 2, 0])}, reverse=True
    )
    pending_ver_hours = max(1, int(cfg.get("pending_verification_hours", 12)))

    checked = 0
    sent = 0

    # 1. Task approaching & overdue reminders
    open_tasks = list(
        db.scalars(
            select(Task).where(
                Task.is_archived.is_(False),
                Task.status.in_(
                    [
                        TaskStatus.PENDING.value,
                        TaskStatus.IN_PROGRESS.value,
                        TaskStatus.REJECTED.value,
                        TaskStatus.OVERDUE.value,
                    ]
                ),
            )
        )
        .unique()
        .all()
    )

    for task in open_tasks:
        checked += 1
        rec_uid = notification_service.resolve_user_id_for_employee(db, task.assigned_employee_id)
        if rec_uid is None:
            continue
        due_t = task.due_time or (task.session.end_time if task.session else None) or time(23, 59)
        deadline_biz = datetime.combine(task.due_date, due_t, tzinfo=tz)
        delta_hours = (deadline_biz - now_biz).total_seconds() / 3600.0

        if delta_hours < 0 or task.status == TaskStatus.OVERDUE.value:
            if task.status != TaskStatus.OVERDUE.value:
                task.status = TaskStatus.OVERDUE.value
            ev_key = f"task_overdue:{task.id}:{task.due_date.isoformat()}:{rec_uid}"
            if _record_reminder_once(
                db,
                event_key=ev_key,
                entity_type="task",
                entity_id=task.id,
                recipient_user_id=rec_uid,
                reminder_kind="overdue",
            ):
                n = notification_service.notify_user(
                    db,
                    recipient_user_id=rec_uid,
                    notification_type=NotificationType.TASK_OVERDUE,
                    category=NotificationCategory.TASKS,
                    title=f"Overdue Task: {task.title}",
                    message=f"Task {task.task_code} passed its deadline ({task.due_date}). Please execute and submit immediately.",
                    entity_type="task",
                    entity_id=task.id,
                    is_mandatory=True,
                    settings=settings,
                    email_template_key="task_due_reminder",
                    email_dedupe_key=f"email:{ev_key}",
                )
                if n:
                    sent += 1
        else:
            for hrs in hours_list:
                if delta_hours <= max(0.5, float(hrs)):
                    ev_key = f"task_due:{hrs}h:{task.id}:{task.due_date.isoformat()}:{rec_uid}"
                    if _record_reminder_once(
                        db,
                        event_key=ev_key,
                        entity_type="task",
                        entity_id=task.id,
                        recipient_user_id=rec_uid,
                        reminder_kind=f"{hrs}h_before",
                    ):
                        n = notification_service.notify_user(
                            db,
                            recipient_user_id=rec_uid,
                            notification_type=NotificationType.TASK_DUE_REMINDER,
                            category=NotificationCategory.TASKS,
                            title=f"Due Reminder ({hrs}h): {task.title}",
                            message=f"Task {task.task_code} is due on {task.due_date}.",
                            entity_type="task",
                            entity_id=task.id,
                            settings=settings,
                            email_template_key="task_due_reminder",
                            email_dedupe_key=f"email:{ev_key}",
                        )
                        if n:
                            sent += 1

    # 2. Pending Verification SLA reminders to reviewers
    submitted_tasks = list(
        db.scalars(
            select(Task).where(
                Task.is_archived.is_(False),
                Task.status == TaskStatus.SUBMITTED_FOR_VERIFICATION.value,
                Task.submitted_at.is_not(None),
            )
        )
        .unique()
        .all()
    )
    for task in submitted_tasks:
        checked += 1
        sub_at = _to_utc(task.submitted_at)
        if sub_at and (now_utc - sub_at).total_seconds() / 3600.0 >= pending_ver_hours:
            mgr_ids = notification_service.resolve_scoped_manager_user_ids(
                db,
                organization_id=task.organization_id,
                branch_id=task.branch_id,
                department_id=task.department_id,
                exclude_user_id=task.submitted_by_user_id,
            )
            for mid in mgr_ids:
                ev_key = f"pending_verif:{task.id}:{sub_at.date().isoformat()}:{mid}"
                if _record_reminder_once(
                    db,
                    event_key=ev_key,
                    entity_type="task",
                    entity_id=task.id,
                    recipient_user_id=mid,
                    reminder_kind="pending_verification",
                ):
                    n = notification_service.notify_user(
                        db,
                        recipient_user_id=mid,
                        notification_type=NotificationType.TASK_DUE_REMINDER,
                        category=NotificationCategory.VERIFICATION,
                        title=f"Verification Awaiting Review: {task.title}",
                        message=f"Submitted task {task.task_code} has awaited verification for >= {pending_ver_hours}h.",
                        entity_type="task",
                        entity_id=task.id,
                        settings=settings,
                    )
                    if n:
                        sent += 1

    # 3. Checklist pending & missed reminders
    incomplete_cls = list(
        db.scalars(
            select(ChecklistInstance).where(
                ChecklistInstance.status != ChecklistInstanceStatus.COMPLETED.value,
                ChecklistInstance.scheduled_date <= today_biz,
            )
        )
        .unique()
        .all()
    )
    for cl in incomplete_cls:
        checked += 1
        pending_cnt = sum(1 for item in cl.items if not item.is_completed)
        if pending_cnt == 0:
            continue
        is_missed = cl.scheduled_date < today_biz
        recipients: list[uuid.UUID] = []
        emp_uid = notification_service.resolve_user_id_for_employee(db, cl.assigned_employee_id)
        if emp_uid is not None:
            recipients.append(emp_uid)
        else:
            recipients.extend(
                notification_service.resolve_scoped_manager_user_ids(
                    db,
                    organization_id=cl.organization_id,
                    branch_id=cl.branch_id,
                    department_id=cl.department_id,
                    role_codes=(RoleCode.BRANCH_MANAGER.value, RoleCode.DEPARTMENT_MANAGER.value),
                )
            )
        kind = "checklist_missed" if is_missed else "checklist_pending"
        ntype = (
            NotificationType.CHECKLIST_MISSED if is_missed else NotificationType.CHECKLIST_PENDING_REMINDER
        )
        for uid in recipients:
            ev_key = f"{kind}:{cl.id}:{today_biz.isoformat()}:{uid}"
            if _record_reminder_once(
                db,
                event_key=ev_key,
                entity_type="checklist_instance",
                entity_id=cl.id,
                recipient_user_id=uid,
                reminder_kind=kind,
            ):
                n = notification_service.notify_user(
                    db,
                    recipient_user_id=uid,
                    notification_type=ntype,
                    category=NotificationCategory.CHECKLISTS,
                    title=(
                        f"Missed Daily Checklist: {cl.template.title}"
                        if is_missed
                        else f"Pending Checklist Items ({pending_cnt}): {cl.template.title}"
                    ),
                    message=f"{cl.branch.name} checklist for {cl.scheduled_date} has {pending_cnt} pending item(s).",
                    entity_type="checklist_instance",
                    entity_id=cl.id,
                    is_mandatory=is_missed,
                    settings=settings,
                )
                if n:
                    sent += 1

    # 4. FMS stage deadline & overdue reminders
    active_stages = list(
        db.scalars(
            select(FmsStageInstance)
            .join(FmsFlowInstance, FmsStageInstance.flow_instance_id == FmsFlowInstance.id)
            .where(
                FmsFlowInstance.status == FmsFlowStatus.IN_PROGRESS.value,
                FmsStageInstance.status == FmsStageStatus.IN_PROGRESS.value,
                FmsStageInstance.due_at.is_not(None),
            )
        )
        .unique()
        .all()
    )
    for st in active_stages:
        checked += 1
        due_utc = _to_utc(st.due_at)
        if due_utc is None:
            continue
        flow = st.flow_instance
        rec_uid = notification_service.resolve_user_id_for_employee(db, st.assigned_employee_id)
        recipients = (
            [rec_uid]
            if rec_uid is not None
            else notification_service.resolve_scoped_manager_user_ids(
                db,
                organization_id=flow.organization_id,
                branch_id=flow.branch_id,
                department_id=st.department_id or flow.department_id,
            )
        )
        hrs_left = (due_utc - now_utc).total_seconds() / 3600.0
        is_overdue = hrs_left < 0
        if is_overdue or hrs_left <= 2:
            kind = "fms_stage_overdue" if is_overdue else "fms_stage_deadline"
            ntype = (
                NotificationType.FMS_STAGE_OVERDUE
                if is_overdue
                else NotificationType.FMS_STAGE_DEADLINE
            )
            for uid in recipients:
                ev_key = f"{kind}:{st.id}:{due_utc.date().isoformat()}:{uid}"
                if _record_reminder_once(
                    db,
                    event_key=ev_key,
                    entity_type="fms_flow",
                    entity_id=flow.id,
                    recipient_user_id=uid,
                    reminder_kind=kind,
                ):
                    n = notification_service.notify_user(
                        db,
                        recipient_user_id=uid,
                        notification_type=ntype,
                        category=NotificationCategory.FMS,
                        title=(
                            f"Overdue FMS Stage: {flow.flow_number} (#{st.step_order} {st.name})"
                            if is_overdue
                            else f"FMS Stage Deadline Approaching: {flow.flow_number}"
                        ),
                        message=f"{flow.title} stage '{st.name}' SLA due at {due_utc.isoformat()}.",
                        entity_type="fms_flow",
                        entity_id=flow.id,
                        is_mandatory=is_overdue,
                        settings=settings,
                    )
                    if n:
                        sent += 1

    return checked, sent, f"Evaluated {checked} deadline items; delivered {sent} reminder(s)."


# --- Job 4: Escalation Rule Evaluator ---


def _resolve_escalation_recipients(
    db: Session,
    rule: EscalationRule,
    *,
    branch_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
) -> list[uuid.UUID]:
    if rule.target_user_id is not None:
        return [rule.target_user_id]
    if rule.target_role_code:
        return notification_service.resolve_scoped_manager_user_ids(
            db,
            organization_id=rule.organization_id,
            branch_id=branch_id,
            department_id=department_id,
            role_codes=(rule.target_role_code,),
        )
    return notification_service.resolve_scoped_manager_user_ids(
        db,
        organization_id=rule.organization_id,
        branch_id=branch_id,
        department_id=department_id,
    )


def _create_escalation_if_new(
    db: Session,
    rule: EscalationRule,
    *,
    entity_type: str,
    entity_id: uuid.UUID,
    summary: str,
    branch_id: uuid.UUID | None,
    department_id: uuid.UUID | None,
    settings: Settings,
) -> int:
    sent = 0
    recipients = _resolve_escalation_recipients(
        db, rule, branch_id=branch_id, department_id=department_id
    )
    for uid in recipients:
        d_key = f"esc:{rule.id}:{entity_type}:{entity_id}:{uid}"
        if db.scalar(select(EscalationEvent.id).where(EscalationEvent.dedupe_key == d_key)) is not None:
            continue
        ev = EscalationEvent(
            organization_id=rule.organization_id,
            rule_id=rule.id,
            dedupe_key=d_key,
            entity_type=entity_type,
            entity_id=entity_id,
            notified_user_id=uid,
            status="open",
            summary=summary,
        )
        db.add(ev)
        db.flush()
        n = notification_service.notify_user(
            db,
            recipient_user_id=uid,
            notification_type=NotificationType.ESCALATION_ALERT,
            category=NotificationCategory.ESCALATION,
            title=f"SLA Escalation ({rule.code}): {rule.name}",
            message=summary,
            entity_type=entity_type,
            entity_id=entity_id,
            is_mandatory=True,
            settings=settings,
            email_template_key="escalation_alert",
            email_dedupe_key=f"email:{d_key}",
        )
        if n:
            sent += 1
    return sent


def _execute_escalation_job(
    db: Session, job: AutomationJob, settings: Settings
) -> tuple[int, int, str]:
    tz = _get_zone(job.timezone_name, settings.business_timezone)
    now_utc = datetime.now(timezone.utc)
    now_biz = now_utc.astimezone(tz)
    rules = list(
        db.scalars(select(EscalationRule).where(EscalationRule.is_active.is_(True))).unique().all()
    )

    evaluated = 0
    escalated_notifs = 0

    for rule in rules:
        evaluated += 1
        delay = timedelta(hours=rule.delay_hours)

        if rule.trigger_type == EscalationTriggerType.OVERDUE_TASK.value:
            q = select(Task).where(
                Task.organization_id == rule.organization_id,
                Task.is_archived.is_(False),
                Task.status.in_(
                    [TaskStatus.PENDING.value, TaskStatus.IN_PROGRESS.value, TaskStatus.OVERDUE.value, TaskStatus.REJECTED.value]
                ),
            )
            if rule.branch_id is not None:
                q = q.where(Task.branch_id == rule.branch_id)
            if rule.department_id is not None:
                q = q.where(Task.department_id == rule.department_id)
            for t in db.scalars(q).unique().all():
                due_t = t.due_time or time(23, 59)
                deadline_biz = datetime.combine(t.due_date, due_t, tzinfo=tz)
                if now_biz >= deadline_biz + delay:
                    escalated_notifs += _create_escalation_if_new(
                        db,
                        rule,
                        entity_type="task",
                        entity_id=t.id,
                        summary=f"Task {t.task_code} ('{t.title}') exceeded due date {t.due_date} by >= {rule.delay_hours}h.",
                        branch_id=t.branch_id,
                        department_id=t.department_id,
                        settings=settings,
                    )

        elif rule.trigger_type == EscalationTriggerType.PENDING_VERIFICATION.value:
            q = select(Task).where(
                Task.organization_id == rule.organization_id,
                Task.is_archived.is_(False),
                Task.status == TaskStatus.SUBMITTED_FOR_VERIFICATION.value,
                Task.submitted_at.is_not(None),
            )
            if rule.branch_id is not None:
                q = q.where(Task.branch_id == rule.branch_id)
            if rule.department_id is not None:
                q = q.where(Task.department_id == rule.department_id)
            for t in db.scalars(q).unique().all():
                sub_at = _to_utc(t.submitted_at)
                if sub_at and now_utc >= sub_at + delay:
                    escalated_notifs += _create_escalation_if_new(
                        db,
                        rule,
                        entity_type="task",
                        entity_id=t.id,
                        summary=f"Verification pending >= {rule.delay_hours}h for task {t.task_code} ('{t.title}').",
                        branch_id=t.branch_id,
                        department_id=t.department_id,
                        settings=settings,
                    )

        elif rule.trigger_type == EscalationTriggerType.OVERDUE_CHECKLIST.value:
            q = select(ChecklistInstance).where(
                ChecklistInstance.organization_id == rule.organization_id,
                ChecklistInstance.status != ChecklistInstanceStatus.COMPLETED.value,
                ChecklistInstance.scheduled_date < now_biz.date(),
            )
            if rule.branch_id is not None:
                q = q.where(ChecklistInstance.branch_id == rule.branch_id)
            if rule.department_id is not None:
                q = q.where(ChecklistInstance.department_id == rule.department_id)
            for cl in db.scalars(q).unique().all():
                cutoff = datetime.combine(cl.scheduled_date, time(23, 59), tzinfo=tz) + delay
                if now_biz >= cutoff:
                    escalated_notifs += _create_escalation_if_new(
                        db,
                        rule,
                        entity_type="checklist_instance",
                        entity_id=cl.id,
                        summary=f"Daily checklist '{cl.template.title}' ({cl.scheduled_date}) incomplete after SLA delay.",
                        branch_id=cl.branch_id,
                        department_id=cl.department_id,
                        settings=settings,
                    )

        elif rule.trigger_type == EscalationTriggerType.OVERDUE_FMS_STAGE.value:
            q = (
                select(FmsStageInstance)
                .join(FmsFlowInstance, FmsStageInstance.flow_instance_id == FmsFlowInstance.id)
                .where(
                    FmsFlowInstance.organization_id == rule.organization_id,
                    FmsFlowInstance.status == FmsFlowStatus.IN_PROGRESS.value,
                    FmsStageInstance.status == FmsStageStatus.IN_PROGRESS.value,
                    FmsStageInstance.due_at.is_not(None),
                )
            )
            if rule.branch_id is not None:
                q = q.where(FmsFlowInstance.branch_id == rule.branch_id)
            if rule.department_id is not None:
                q = q.where(FmsFlowInstance.department_id == rule.department_id)
            for st in db.scalars(q).unique().all():
                due_utc = _to_utc(st.due_at)
                if due_utc and now_utc >= due_utc + delay:
                    flow = st.flow_instance
                    escalated_notifs += _create_escalation_if_new(
                        db,
                        rule,
                        entity_type="fms_flow",
                        entity_id=flow.id,
                        summary=f"FMS flow {flow.flow_number} stage #{st.step_order} ('{st.name}') overdue >= {rule.delay_hours}h.",
                        branch_id=flow.branch_id,
                        department_id=st.department_id or flow.department_id,
                        settings=settings,
                    )

    return evaluated, escalated_notifs, f"Evaluated {evaluated} escalation rule(s); sent {escalated_notifs} alert(s)."


_JOB_EXECUTORS = {
    AutomationJobKey.TASK_RECURRENCE_GENERATOR.value: _execute_task_recurrence_job,
    AutomationJobKey.DAILY_CHECKLIST_GENERATOR.value: _execute_checklist_generation_job,
    AutomationJobKey.DEADLINE_REMINDERS.value: _execute_deadline_reminders_job,
    AutomationJobKey.ESCALATION_EVALUATOR.value: _execute_escalation_job,
}


def run_automation_job(
    db: Session,
    job_key: str,
    *,
    triggered_by: str = "scheduler",
    actor: User | None = None,
    settings: Settings | None = None,
) -> AutomationJobRun:
    """Execute an automation job with PostgreSQL advisory lock & full run history logging."""
    cfg = settings or get_settings()
    job = db.scalar(select(AutomationJob).where(AutomationJob.job_key == job_key))
    if job is None:
        raise NotFoundError(f"Automation job '{job_key}' not found.")

    executor = _JOB_EXECUTORS.get(job_key)
    if executor is None:
        raise BadRequestError(f"No executor registered for job '{job_key}'.")

    now_utc = datetime.now(timezone.utc)
    lock_id = _try_acquire_pg_lock(db, job_key)
    if lock_id is None:
        run = AutomationJobRun(
            job_id=job.id,
            job_key=job.job_key,
            triggered_by=triggered_by,
            triggered_by_user_id=actor.id if actor else None,
            status="skipped_locked",
            started_at=now_utc,
            finished_at=now_utc,
            summary_message="Skipped execution because another worker holds the job lock.",
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    run = AutomationJobRun(
        job_id=job.id,
        job_key=job.job_key,
        triggered_by=triggered_by,
        triggered_by_user_id=actor.id if actor else None,
        status="running",
        started_at=now_utc,
    )
    db.add(run)
    job.last_status = "running"
    db.commit()
    db.refresh(run)

    try:
        items_processed, notifications_sent, summary = executor(db, job, cfg)
        finished = datetime.now(timezone.utc)
        run.status = "success"
        run.finished_at = finished
        run.items_processed = items_processed
        run.notifications_sent = notifications_sent
        run.summary_message = summary
        job.last_run_at = finished
        job.next_run_at = compute_next_run_at(job, finished)
        job.last_status = "success"
        job.last_error = None
        if actor is not None:
            audit_service.record_audit(
                db,
                event_type="automation_job.executed_manually",
                entity_type="automation_job",
                entity_id=job.id,
                actor=actor,
                description=f"Manually executed automation job '{job.name}': {summary}",
                changes={
                    "job_key": job.job_key,
                    "items_processed": items_processed,
                    "notifications_sent": notifications_sent,
                },
            )
        db.commit()
    except Exception as exc:
        db.rollback()
        finished = datetime.now(timezone.utc)
        run_obj = db.get(AutomationJobRun, run.id)
        job_obj = db.get(AutomationJob, job.id)
        err_msg = f"{type(exc).__name__}: {str(exc)[:500]}"
        if run_obj is not None:
            run_obj.status = "failed"
            run_obj.finished_at = finished
            run_obj.error_detail = err_msg
        if job_obj is not None:
            job_obj.last_run_at = finished
            job_obj.next_run_at = compute_next_run_at(job_obj, finished)
            job_obj.last_status = "failed"
            job_obj.last_error = err_msg
        audit_service.record_audit(
            db,
            event_type="automation_job.failed",
            entity_type="automation_job",
            entity_id=job.id,
            actor=actor,
            description=f"Automation job '{job.name}' failed: {err_msg}",
        )
        db.commit()
        run = run_obj or run
    finally:
        _release_pg_lock(db, lock_id)

    db.refresh(run)
    return run


def run_due_jobs_cycle(settings: Settings | None = None) -> int:
    """Called periodically by FastAPI background scheduler loop."""
    from app.db.session import SessionLocal

    cfg = settings or get_settings()
    now_utc = datetime.now(timezone.utc)
    executed = 0
    with SessionLocal() as db:
        due_jobs = list(
            db.scalars(
                select(AutomationJob).where(
                    AutomationJob.is_enabled.is_(True),
                )
            ).all()
        )
        for job in due_jobs:
            nxt = _to_utc(job.next_run_at)
            if nxt is None or nxt <= now_utc:
                run_automation_job(db, job.job_key, triggered_by="scheduler", settings=cfg)
                executed += 1
    return executed


# --- Admin Management Services ---


def list_jobs(db: Session) -> list[AutomationJob]:
    return list(db.scalars(select(AutomationJob).order_by(AutomationJob.job_key.asc())).all())


def update_job(
    db: Session,
    actor: User,
    job_key: str,
    payload: AutomationJobUpdate,
) -> AutomationJob:
    job = db.scalar(select(AutomationJob).where(AutomationJob.job_key == job_key))
    if job is None:
        raise NotFoundError("Automation job not found.")

    updates = payload.model_dump(exclude_unset=True)
    clear_time = updates.pop("clear_run_at_time", False)
    before = {
        "is_enabled": job.is_enabled,
        "interval_minutes": job.interval_minutes,
        "run_at_time": str(job.run_at_time) if job.run_at_time else None,
        "timezone_name": job.timezone_name,
    }
    if "timezone_name" in updates and updates["timezone_name"]:
        _get_zone(updates["timezone_name"])
        try:
            ZoneInfo(updates["timezone_name"])
        except ZoneInfoNotFoundError as exc:
            raise BadRequestError(f"Unknown timezone '{updates['timezone_name']}'.") from exc

    for field, val in updates.items():
        setattr(job, field, val)
    if clear_time:
        job.run_at_time = None

    job.next_run_at = compute_next_run_at(job) if job.is_enabled else None

    audit_service.record_audit(
        db,
        event_type="automation_job.updated",
        entity_type="automation_job",
        entity_id=job.id,
        actor=actor,
        description=f"Updated automation job '{job.name}' ({'enabled' if job.is_enabled else 'disabled'})",
        changes={
            "before": before,
            "after": {
                "is_enabled": job.is_enabled,
                "interval_minutes": job.interval_minutes,
                "run_at_time": str(job.run_at_time) if job.run_at_time else None,
                "timezone_name": job.timezone_name,
            },
        },
    )
    db.commit()
    db.refresh(job)
    return job


def list_job_runs(
    db: Session,
    *,
    job_key: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[AutomationJobRun], int, int]:
    stmt = select(AutomationJobRun).order_by(AutomationJobRun.started_at.desc())
    if job_key:
        stmt = stmt.where(AutomationJobRun.job_key == job_key)
    if status:
        stmt = stmt.where(AutomationJobRun.status == status)
    return paginate_select(db, stmt, page, page_size)


def list_escalation_rules(db: Session, actor: User) -> list[EscalationRule]:
    stmt = (
        select(EscalationRule)
        .where(EscalationRule.organization_id == actor.organization_id)
        .order_by(EscalationRule.code.asc())
    )
    allowed = get_accessible_branch_ids(actor)
    if allowed is not None:
        stmt = stmt.where(
            (EscalationRule.branch_id.is_(None)) | (EscalationRule.branch_id.in_(allowed))
        )
    return list(db.scalars(stmt).unique().all())


def create_escalation_rule(
    db: Session, actor: User, payload: EscalationRuleCreate
) -> EscalationRule:
    if (
        db.scalar(
            select(EscalationRule).where(
                EscalationRule.organization_id == actor.organization_id,
                EscalationRule.code == payload.code,
            )
        )
        is not None
    ):
        raise ConflictError(f"Escalation rule code '{payload.code}' already exists.")
    if payload.branch_id is not None:
        b = db.get(Branch, payload.branch_id)
        if b is None or b.organization_id != actor.organization_id:
            raise NotFoundError("Selected branch not found.")
    if payload.department_id is not None:
        d = db.get(Department, payload.department_id)
        if d is None or d.organization_id != actor.organization_id:
            raise NotFoundError("Selected department not found.")
    if payload.target_user_id is not None:
        u = db.get(User, payload.target_user_id)
        if u is None or u.organization_id != actor.organization_id:
            raise NotFoundError("Selected target user not found.")
    rule = EscalationRule(
        organization_id=actor.organization_id,
        code=payload.code,
        name=payload.name,
        trigger_type=payload.trigger_type.value,
        delay_hours=payload.delay_hours,
        target_role_code=payload.target_role_code.value if payload.target_role_code else None,
        target_user_id=payload.target_user_id,
        branch_id=payload.branch_id,
        department_id=payload.department_id,
        is_active=payload.is_active,
    )
    db.add(rule)
    db.flush()
    audit_service.record_audit(
        db,
        event_type="escalation_rule.created",
        entity_type="escalation_rule",
        entity_id=rule.id,
        actor=actor,
        branch_id=rule.branch_id,
        department_id=rule.department_id,
        description=f"Created escalation rule {rule.name} ({rule.code})",
        changes={"after": payload.model_dump(mode="json")},
    )
    db.commit()
    db.refresh(rule)
    return rule


def update_escalation_rule(
    db: Session,
    actor: User,
    rule_id: uuid.UUID,
    payload: EscalationRuleUpdate,
) -> EscalationRule:
    rule = db.get(EscalationRule, rule_id)
    if rule is None or rule.organization_id != actor.organization_id:
        raise NotFoundError("Escalation rule not found.")
    updates = payload.model_dump(exclude_unset=True)
    clear_target_user = updates.pop("clear_target_user", False)
    before = {
        "name": rule.name,
        "delay_hours": rule.delay_hours,
        "target_role_code": rule.target_role_code,
        "is_active": rule.is_active,
    }
    for field, val in updates.items():
        if field == "target_role_code" and val is not None:
            setattr(rule, field, val.value if hasattr(val, "value") else val)
        else:
            setattr(rule, field, val)
    if clear_target_user:
        rule.target_user_id = None

    audit_service.record_audit(
        db,
        event_type="escalation_rule.updated",
        entity_type="escalation_rule",
        entity_id=rule.id,
        actor=actor,
        branch_id=rule.branch_id,
        department_id=rule.department_id,
        description=f"Updated escalation rule {rule.name} ({rule.code})",
        changes={
            "before": before,
            "after": {
                "name": rule.name,
                "delay_hours": rule.delay_hours,
                "target_role_code": rule.target_role_code,
                "is_active": rule.is_active,
            },
        },
    )
    db.commit()
    db.refresh(rule)
    return rule


def list_escalation_events(
    db: Session,
    actor: User,
    *,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[EscalationEvent], int, int]:
    stmt = (
        select(EscalationEvent)
        .where(EscalationEvent.organization_id == actor.organization_id)
        .order_by(EscalationEvent.escalated_at.desc())
    )
    if actor.role.code not in (RoleCode.SUPER_ADMIN.value, RoleCode.ADMIN.value):
        stmt = stmt.where(EscalationEvent.notified_user_id == actor.id)
    if status:
        stmt = stmt.where(EscalationEvent.status == status)
    return paginate_select(db, stmt, page, page_size)


def update_escalation_event_status(
    db: Session,
    actor: User,
    event_id: uuid.UUID,
    status: str,
) -> EscalationEvent:
    ev = db.get(EscalationEvent, event_id)
    if ev is None or ev.organization_id != actor.organization_id:
        raise NotFoundError("Escalation event not found.")
    ev.status = status
    if status == "resolved":
        ev.resolved_at = datetime.now(timezone.utc)
    audit_service.record_audit(
        db,
        event_type="escalation_event.updated",
        entity_type="escalation_event",
        entity_id=ev.id,
        actor=actor,
        description=f"Marked escalation event {ev.id} as {status}",
    )
    db.commit()
    db.refresh(ev)
    return ev

