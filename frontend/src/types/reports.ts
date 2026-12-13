export type ReportDatePreset =
  | "today"
  | "yesterday"
  | "this_week"
  | "this_month"
  | "previous_month"
  | "custom"
  | "all";

export type ReportExportFormat = "csv" | "xlsx" | "pdf";

export type ReportType =
  | "overview"
  | "tasks"
  | "employees"
  | "branches"
  | "departments"
  | "checklists"
  | "verification"
  | "fms";

export interface ChartPointOut {
  key: string;
  label: string;
  count: number;
}

export interface TrendPointOut {
  date: string;
  created_count: number;
  completed_count: number;
}

export interface ChecklistTrendPointOut {
  date: string;
  total_items: number;
  completed_items: number;
  completion_rate: number;
}

export interface ScopeMetaOut {
  preset: ReportDatePreset;
  date_from: string | null;
  date_to: string | null;
  branch_id: string | null;
  branch_name: string | null;
  department_id: string | null;
  department_name: string | null;
  generated_at: string;
}

export interface BranchComparisonChartPoint {
  branch_name: string;
  assigned_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
}

export interface DepartmentComparisonChartPoint {
  department_name: string;
  assigned_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
}

export interface MisOverviewReportOut {
  meta: ScopeMetaOut;
  total_branches: number;
  total_active_employees: number;
  total_tasks: number;
  pending_tasks: number;
  in_progress_tasks: number;
  submitted_tasks: number;
  approved_tasks: number;
  rejected_tasks: number;
  overdue_tasks: number;
  delegated_tasks: number;
  checklist_completion_rate: number;
  active_fms_flows: number;
  completed_fms_flows: number;
  overdue_fms_stages: number;
  task_status_distribution: ChartPointOut[];
  daily_completion_trend: TrendPointOut[];
  fms_status_distribution: ChartPointOut[];
  checklist_completion_trend: ChecklistTrendPointOut[];
  branch_comparison: BranchComparisonChartPoint[];
  department_comparison: DepartmentComparisonChartPoint[];
  formulas: Record<string, string>;
}

export interface TaskReportRowOut {
  task_id: string;
  task_code: string;
  title: string;
  branch_name: string;
  department_name: string | null;
  assigned_employee_name: string | null;
  priority: string;
  status: string;
  due_date: string;
  is_delegated: boolean;
  is_overdue: boolean;
  rejection_count: number;
  completion_hours: number | null;
  verification_hours: number | null;
}

export interface TaskPerformanceReportOut {
  meta: ScopeMetaOut;
  summary: {
    tasks_created: number;
    tasks_assigned: number;
    tasks_completed: number;
    tasks_approved: number;
    tasks_rejected: number;
    tasks_pending: number;
    tasks_in_progress: number;
    tasks_submitted: number;
    tasks_overdue: number;
    completion_percentage: number;
    avg_completion_hours: number | null;
    avg_verification_hours: number | null;
    repeatedly_rejected_tasks: number;
    delegated_tasks: number;
  };
  status_distribution: ChartPointOut[];
  daily_completion_trend: TrendPointOut[];
  items: TaskReportRowOut[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  formulas: Record<string, string>;
}

export interface EmployeePerformanceRowOut {
  employee_id: string;
  employee_code: string;
  employee_name: string;
  branch_name: string;
  department_name: string | null;
  assigned_tasks: number;
  completed_tasks: number;
  approved_tasks: number;
  rejected_tasks: number;
  pending_tasks: number;
  overdue_tasks: number;
  completion_percentage: number;
  avg_completion_hours: number | null;
}

export interface EmployeePerformanceReportOut {
  meta: ScopeMetaOut;
  items: EmployeePerformanceRowOut[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  formulas: Record<string, string>;
}

export interface BranchPerformanceRowOut {
  branch_id: string;
  branch_code: string;
  branch_name: string;
  total_employees: number;
  total_assigned_tasks: number;
  completed_tasks: number;
  pending_tasks: number;
  overdue_tasks: number;
  checklist_completion_rate: number;
  active_fms_flows: number;
  completed_fms_flows: number;
}

export interface BranchPerformanceReportOut {
  meta: ScopeMetaOut;
  items: BranchPerformanceRowOut[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  formulas: Record<string, string>;
}

export interface DepartmentPerformanceRowOut {
  department_id: string;
  department_code: string;
  department_name: string;
  employee_count: number;
  assigned_tasks: number;
  completed_tasks: number;
  approved_tasks: number;
  rejected_tasks: number;
  pending_tasks: number;
  overdue_tasks: number;
  avg_completion_hours: number | null;
}

export interface DepartmentPerformanceReportOut {
  meta: ScopeMetaOut;
  items: DepartmentPerformanceRowOut[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  formulas: Record<string, string>;
}

export interface ChecklistGroupMetricOut {
  group_id: string | null;
  group_name: string;
  instances: number;
  completed_instances: number;
  missed_occurrences: number;
  total_items: number;
  completed_items: number;
  pending_items: number;
  completion_rate: number;
}

export interface ChecklistReportRowOut {
  instance_id: string;
  template_code: string;
  template_title: string;
  branch_name: string;
  department_name: string | null;
  assigned_employee_name: string | null;
  scheduled_date: string;
  status: string;
  total_items: number;
  completed_items: number;
  pending_items: number;
  completion_rate: number;
  is_missed: boolean;
}

export interface ChecklistReportOut {
  meta: ScopeMetaOut;
  summary: {
    total_instances: number;
    completed_instances: number;
    in_progress_instances: number;
    pending_instances: number;
    missed_occurrences: number;
    total_items: number;
    completed_items: number;
    pending_items: number;
    completion_rate: number;
  };
  by_branch: ChecklistGroupMetricOut[];
  by_department: ChecklistGroupMetricOut[];
  by_employee: ChecklistGroupMetricOut[];
  daily_trend: ChecklistTrendPointOut[];
  items: ChecklistReportRowOut[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  formulas: Record<string, string>;
}

export interface ReviewerActivityOut {
  reviewer_id: string | null;
  reviewer_name: string;
  approved_count: number;
  rejected_count: number;
  total_reviewed: number;
  avg_verification_hours: number | null;
}

export interface VerificationOrgBreakdownOut {
  branch_name: string;
  department_name: string | null;
  pending_review: number;
  approved_count: number;
  rejected_count: number;
  avg_verification_hours: number | null;
}

export interface VerificationReportRowOut {
  submission_id: string;
  task_code: string;
  task_title: string;
  submission_number: number;
  branch_name: string;
  department_name: string | null;
  employee_name: string | null;
  reviewer_name: string | null;
  review_status: string;
  submitted_at: string;
  reviewed_at: string | null;
  verification_hours: number | null;
}

export interface VerificationReportOut {
  meta: ScopeMetaOut;
  summary: {
    waiting_for_verification: number;
    approved_submissions: number;
    rejected_submissions: number;
    avg_verification_hours: number | null;
    repeated_rejection_tasks: number;
  };
  reviewer_activity: ReviewerActivityOut[];
  by_branch_department: VerificationOrgBreakdownOut[];
  items: VerificationReportRowOut[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  formulas: Record<string, string>;
}

export interface FmsStageBreakdownOut {
  stage_name: string;
  completed_count: number;
  pending_count: number;
  overdue_count: number;
}

export interface FmsBranchBreakdownOut {
  branch_name: string;
  total_flows: number;
  active_flows: number;
  completed_flows: number;
  overdue_flows: number;
}

export interface FmsTemplateUsageOut {
  template_code: string;
  template_name: string;
  category: string;
  total_flows: number;
  completed_flows: number;
}

export interface FmsReportRowOut {
  flow_id: string;
  flow_number: string;
  title: string;
  template_name: string;
  category: string;
  branch_name: string;
  department_name: string | null;
  status: string;
  current_stage_order: number | null;
  total_stages: number;
  completed_stages: number;
  has_overdue_stage: boolean;
  started_at: string;
  completed_at: string | null;
  completion_hours: number | null;
}

export interface FmsReportOut {
  meta: ScopeMetaOut;
  summary: {
    total_flows: number;
    active_flows: number;
    completed_flows: number;
    on_hold_flows: number;
    cancelled_flows: number;
    overdue_flows: number;
    overdue_stages: number;
    avg_flow_completion_hours: number | null;
  };
  status_distribution: ChartPointOut[];
  stage_summary: FmsStageBreakdownOut[];
  by_branch: FmsBranchBreakdownOut[];
  by_template: FmsTemplateUsageOut[];
  items: FmsReportRowOut[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  formulas: Record<string, string>;
}

export interface ReportFilterParams {
  preset?: ReportDatePreset;
  date_from?: string;
  date_to?: string;
  branch_id?: string;
  department_id?: string;
  employee_id?: string;
  priority?: string;
  status?: string;
  page?: number;
  page_size?: number;
}
