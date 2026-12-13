from __future__ import annotations

from datetime import date, datetime
from enum import Enum
import uuid

from pydantic import BaseModel, Field


class ReportDatePreset(str, Enum):
    TODAY = "today"
    YESTERDAY = "yesterday"
    THIS_WEEK = "this_week"
    THIS_MONTH = "this_month"
    PREVIOUS_MONTH = "previous_month"
    CUSTOM = "custom"
    ALL = "all"


class ReportExportFormat(str, Enum):
    CSV = "csv"
    XLSX = "xlsx"
    PDF = "pdf"


class ReportType(str, Enum):
    OVERVIEW = "overview"
    TASKS = "tasks"
    EMPLOYEES = "employees"
    BRANCHES = "branches"
    DEPARTMENTS = "departments"
    CHECKLISTS = "checklists"
    VERIFICATION = "verification"
    FMS = "fms"


class ChartPointOut(BaseModel):
    key: str
    label: str
    count: int


class TrendPointOut(BaseModel):
    date: str
    created_count: int = 0
    completed_count: int = 0


class ChecklistTrendPointOut(BaseModel):
    date: str
    total_items: int = 0
    completed_items: int = 0
    completion_rate: float = 0.0


class ScopeMetaOut(BaseModel):
    preset: ReportDatePreset
    date_from: date | None = None
    date_to: date | None = None
    branch_id: uuid.UUID | None = None
    branch_name: str | None = None
    department_id: uuid.UUID | None = None
    department_name: str | None = None
    generated_at: datetime


# --- Module 1: MIS Management Dashboard ---


class BranchComparisonChartPoint(BaseModel):
    branch_name: str
    assigned_tasks: int
    completed_tasks: int
    overdue_tasks: int


class DepartmentComparisonChartPoint(BaseModel):
    department_name: str
    assigned_tasks: int
    completed_tasks: int
    overdue_tasks: int


class MisOverviewReportOut(BaseModel):
    meta: ScopeMetaOut
    total_branches: int
    total_active_employees: int
    total_tasks: int
    pending_tasks: int
    in_progress_tasks: int
    submitted_tasks: int
    approved_tasks: int
    rejected_tasks: int
    overdue_tasks: int
    delegated_tasks: int
    checklist_completion_rate: float
    active_fms_flows: int
    completed_fms_flows: int
    overdue_fms_stages: int
    task_status_distribution: list[ChartPointOut] = Field(default_factory=list)
    daily_completion_trend: list[TrendPointOut] = Field(default_factory=list)
    fms_status_distribution: list[ChartPointOut] = Field(default_factory=list)
    checklist_completion_trend: list[ChecklistTrendPointOut] = Field(default_factory=list)
    branch_comparison: list[BranchComparisonChartPoint] = Field(default_factory=list)
    department_comparison: list[DepartmentComparisonChartPoint] = Field(default_factory=list)
    formulas: dict[str, str] = Field(default_factory=dict)


# --- Module 2: Task Performance Report ---


class TaskReportRowOut(BaseModel):
    task_id: uuid.UUID
    task_code: str
    title: str
    branch_name: str
    department_name: str | None = None
    assigned_employee_name: str | None = None
    priority: str
    status: str
    due_date: date
    is_delegated: bool
    is_overdue: bool
    rejection_count: int
    completion_hours: float | None = None
    verification_hours: float | None = None


class TaskReportSummaryOut(BaseModel):
    tasks_created: int
    tasks_assigned: int
    tasks_completed: int
    tasks_approved: int
    tasks_rejected: int
    tasks_pending: int
    tasks_in_progress: int
    tasks_submitted: int
    tasks_overdue: int
    completion_percentage: float
    avg_completion_hours: float | None = None
    avg_verification_hours: float | None = None
    repeatedly_rejected_tasks: int
    delegated_tasks: int


class TaskPerformanceReportOut(BaseModel):
    meta: ScopeMetaOut
    summary: TaskReportSummaryOut
    status_distribution: list[ChartPointOut] = Field(default_factory=list)
    daily_completion_trend: list[TrendPointOut] = Field(default_factory=list)
    items: list[TaskReportRowOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    total_pages: int
    formulas: dict[str, str] = Field(default_factory=dict)


# --- Module 3: Employee Performance Report ---


class EmployeePerformanceRowOut(BaseModel):
    employee_id: uuid.UUID
    employee_code: str
    employee_name: str
    branch_name: str
    department_name: str | None = None
    assigned_tasks: int
    completed_tasks: int
    approved_tasks: int
    rejected_tasks: int
    pending_tasks: int
    overdue_tasks: int
    completion_percentage: float
    avg_completion_hours: float | None = None


class EmployeePerformanceReportOut(BaseModel):
    meta: ScopeMetaOut
    items: list[EmployeePerformanceRowOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    total_pages: int
    formulas: dict[str, str] = Field(default_factory=dict)


# --- Module 4: Branch Performance Report ---


class BranchPerformanceRowOut(BaseModel):
    branch_id: uuid.UUID
    branch_code: str
    branch_name: str
    total_employees: int
    total_assigned_tasks: int
    completed_tasks: int
    pending_tasks: int
    overdue_tasks: int
    checklist_completion_rate: float
    active_fms_flows: int
    completed_fms_flows: int


class BranchPerformanceReportOut(BaseModel):
    meta: ScopeMetaOut
    items: list[BranchPerformanceRowOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    total_pages: int
    formulas: dict[str, str] = Field(default_factory=dict)


# --- Module 5: Department Performance Report ---


class DepartmentPerformanceRowOut(BaseModel):
    department_id: uuid.UUID
    department_code: str
    department_name: str
    employee_count: int
    assigned_tasks: int
    completed_tasks: int
    approved_tasks: int
    rejected_tasks: int
    pending_tasks: int
    overdue_tasks: int
    avg_completion_hours: float | None = None


class DepartmentPerformanceReportOut(BaseModel):
    meta: ScopeMetaOut
    items: list[DepartmentPerformanceRowOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    total_pages: int
    formulas: dict[str, str] = Field(default_factory=dict)


# --- Module 6: Daily Checklist Reports ---


class ChecklistSummaryOut(BaseModel):
    total_instances: int
    completed_instances: int
    in_progress_instances: int
    pending_instances: int
    missed_occurrences: int
    total_items: int
    completed_items: int
    pending_items: int
    completion_rate: float


class ChecklistGroupMetricOut(BaseModel):
    group_id: str | None = None
    group_name: str
    instances: int
    completed_instances: int
    missed_occurrences: int
    total_items: int
    completed_items: int
    pending_items: int
    completion_rate: float


class ChecklistReportRowOut(BaseModel):
    instance_id: uuid.UUID
    template_code: str
    template_title: str
    branch_name: str
    department_name: str | None = None
    assigned_employee_name: str | None = None
    scheduled_date: date
    status: str
    total_items: int
    completed_items: int
    pending_items: int
    completion_rate: float
    is_missed: bool


class ChecklistReportOut(BaseModel):
    meta: ScopeMetaOut
    summary: ChecklistSummaryOut
    by_branch: list[ChecklistGroupMetricOut] = Field(default_factory=list)
    by_department: list[ChecklistGroupMetricOut] = Field(default_factory=list)
    by_employee: list[ChecklistGroupMetricOut] = Field(default_factory=list)
    daily_trend: list[ChecklistTrendPointOut] = Field(default_factory=list)
    items: list[ChecklistReportRowOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    total_pages: int
    formulas: dict[str, str] = Field(default_factory=dict)


# --- Module 7: Verification Reports ---


class ReviewerActivityOut(BaseModel):
    reviewer_id: str | None = None
    reviewer_name: str
    approved_count: int
    rejected_count: int
    total_reviewed: int
    avg_verification_hours: float | None = None


class VerificationOrgBreakdownOut(BaseModel):
    branch_name: str
    department_name: str | None = None
    pending_review: int
    approved_count: int
    rejected_count: int
    avg_verification_hours: float | None = None


class VerificationSummaryOut(BaseModel):
    waiting_for_verification: int
    approved_submissions: int
    rejected_submissions: int
    avg_verification_hours: float | None = None
    repeated_rejection_tasks: int


class VerificationReportRowOut(BaseModel):
    submission_id: uuid.UUID
    task_code: str
    task_title: str
    submission_number: int
    branch_name: str
    department_name: str | None = None
    employee_name: str | None = None
    reviewer_name: str | None = None
    review_status: str
    submitted_at: datetime
    reviewed_at: datetime | None = None
    verification_hours: float | None = None


class VerificationReportOut(BaseModel):
    meta: ScopeMetaOut
    summary: VerificationSummaryOut
    reviewer_activity: list[ReviewerActivityOut] = Field(default_factory=list)
    by_branch_department: list[VerificationOrgBreakdownOut] = Field(default_factory=list)
    items: list[VerificationReportRowOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    total_pages: int
    formulas: dict[str, str] = Field(default_factory=dict)


# --- Module 8: FMS Reports ---


class FmsStageBreakdownOut(BaseModel):
    stage_name: str
    completed_count: int
    pending_count: int
    overdue_count: int


class FmsBranchBreakdownOut(BaseModel):
    branch_name: str
    total_flows: int
    active_flows: int
    completed_flows: int
    overdue_flows: int


class FmsTemplateUsageOut(BaseModel):
    template_code: str
    template_name: str
    category: str
    total_flows: int
    completed_flows: int


class FmsReportSummaryOut(BaseModel):
    total_flows: int
    active_flows: int
    completed_flows: int
    on_hold_flows: int
    cancelled_flows: int
    overdue_flows: int
    overdue_stages: int
    avg_flow_completion_hours: float | None = None


class FmsReportRowOut(BaseModel):
    flow_id: uuid.UUID
    flow_number: str
    title: str
    template_name: str
    category: str
    branch_name: str
    department_name: str | None = None
    status: str
    current_stage_order: int | None = None
    total_stages: int
    completed_stages: int
    has_overdue_stage: bool
    started_at: datetime
    completed_at: datetime | None = None
    completion_hours: float | None = None


class FmsReportOut(BaseModel):
    meta: ScopeMetaOut
    summary: FmsReportSummaryOut
    status_distribution: list[ChartPointOut] = Field(default_factory=list)
    stage_summary: list[FmsStageBreakdownOut] = Field(default_factory=list)
    by_branch: list[FmsBranchBreakdownOut] = Field(default_factory=list)
    by_template: list[FmsTemplateUsageOut] = Field(default_factory=list)
    items: list[FmsReportRowOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    total_pages: int
    formulas: dict[str, str] = Field(default_factory=dict)
