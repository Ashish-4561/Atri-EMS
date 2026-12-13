from __future__ import annotations

from datetime import date
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.task import TaskPriority, TaskStatus
from app.models.user import User
from app.schemas.reports import (
    BranchPerformanceReportOut,
    ChecklistReportOut,
    DepartmentPerformanceReportOut,
    EmployeePerformanceReportOut,
    FmsReportOut,
    MisOverviewReportOut,
    ReportDatePreset,
    ReportExportFormat,
    ReportType,
    TaskPerformanceReportOut,
    VerificationReportOut,
)
from app.services import export_service, report_service

router = APIRouter(prefix="/reports", tags=["Reports & MIS"])


@router.get("/overview", response_model=MisOverviewReportOut)
def mis_overview(
    preset: ReportDatePreset = Query(default=ReportDatePreset.THIS_MONTH),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MisOverviewReportOut:
    return report_service.get_mis_overview_report(
        db,
        current_user,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
    )


@router.get("/tasks", response_model=TaskPerformanceReportOut)
def task_performance_report(
    preset: ReportDatePreset = Query(default=ReportDatePreset.ALL),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    employee_id: uuid.UUID | None = Query(default=None),
    priority: TaskPriority | None = Query(default=None),
    status: TaskStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskPerformanceReportOut:
    return report_service.get_task_performance_report(
        db,
        current_user,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
        employee_id=employee_id,
        priority=priority,
        status=status,
        page=page,
        page_size=page_size,
    )


@router.get("/employees", response_model=EmployeePerformanceReportOut)
def employee_performance_report(
    preset: ReportDatePreset = Query(default=ReportDatePreset.ALL),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    employee_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmployeePerformanceReportOut:
    return report_service.get_employee_performance_report(
        db,
        current_user,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
        employee_id=employee_id,
        page=page,
        page_size=page_size,
    )


@router.get("/branches", response_model=BranchPerformanceReportOut)
def branch_performance_report(
    preset: ReportDatePreset = Query(default=ReportDatePreset.ALL),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BranchPerformanceReportOut:
    return report_service.get_branch_performance_report(
        db,
        current_user,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        page=page,
        page_size=page_size,
    )


@router.get("/departments", response_model=DepartmentPerformanceReportOut)
def department_performance_report(
    preset: ReportDatePreset = Query(default=ReportDatePreset.ALL),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DepartmentPerformanceReportOut:
    return report_service.get_department_performance_report(
        db,
        current_user,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
        page=page,
        page_size=page_size,
    )


@router.get("/checklists", response_model=ChecklistReportOut)
def checklist_report(
    preset: ReportDatePreset = Query(default=ReportDatePreset.ALL),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    employee_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChecklistReportOut:
    return report_service.get_checklist_report(
        db,
        current_user,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
        employee_id=employee_id,
        page=page,
        page_size=page_size,
    )


@router.get("/verification", response_model=VerificationReportOut)
def verification_report(
    preset: ReportDatePreset = Query(default=ReportDatePreset.ALL),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    employee_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VerificationReportOut:
    return report_service.get_verification_report(
        db,
        current_user,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
        employee_id=employee_id,
        page=page,
        page_size=page_size,
    )


@router.get("/fms", response_model=FmsReportOut)
def fms_report(
    preset: ReportDatePreset = Query(default=ReportDatePreset.ALL),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FmsReportOut:
    return report_service.get_fms_report(
        db,
        current_user,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
        page=page,
        page_size=page_size,
    )


@router.get("/export")
def export_report(
    report_type: ReportType = Query(...),
    export_format: ReportExportFormat = Query(alias="format"),
    preset: ReportDatePreset = Query(default=ReportDatePreset.ALL),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    department_id: uuid.UUID | None = Query(default=None),
    employee_id: uuid.UUID | None = Query(default=None),
    priority: TaskPriority | None = Query(default=None),
    status: TaskStatus | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    content, media_type, filename = export_service.export_report_file(
        db,
        current_user,
        report_type=report_type,
        export_format=export_format,
        preset=preset,
        date_from=date_from,
        date_to=date_to,
        branch_id=branch_id,
        department_id=department_id,
        employee_id=employee_id,
        priority=priority,
        status=status,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
