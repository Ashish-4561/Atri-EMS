import type { BranchRef, DepartmentRef, EmployeeRef } from "./organization";

export type TaskPriority = "low" | "medium" | "high" | "critical";

export type TaskStatus =
  | "pending"
  | "in_progress"
  | "submitted_for_verification"
  | "approved"
  | "rejected"
  | "overdue"
  | "cancelled";

export type RecurrenceFrequency = "daily" | "weekly" | "monthly";

export type AssignmentType = "assigned" | "delegated" | "reassigned";

export type SubmissionReviewStatus = "pending_review" | "approved" | "rejected";

export type TaskActivityType =
  | "task_created"
  | "task_assigned"
  | "task_delegated"
  | "task_reassigned"
  | "task_started"
  | "progress_updated"
  | "note_added"
  | "task_submitted"
  | "task_resubmitted"
  | "task_approved"
  | "task_rejected"
  | "task_archived"
  | "task_restored"
  | "status_changed";

export type ChecklistInstanceStatus = "pending" | "in_progress" | "completed";

export interface TaskSessionRef {
  id: string;
  code: string;
  name: string;
  start_time: string | null;
  end_time: string | null;
  is_active: boolean;
}

export interface TaskSessionOut extends TaskSessionRef {
  display_order: number;
  created_at: string;
  updated_at: string;
}

export interface TaskSessionPayload {
  code: string;
  name: string;
  start_time?: string | null;
  end_time?: string | null;
  clear_times?: boolean;
  display_order: number;
  is_active: boolean;
}

export interface ActorRef {
  id: string;
  full_name: string;
  email: string;
}

export interface TaskAssignmentOut {
  id: string;
  employee_id: string;
  employee: EmployeeRef;
  previous_employee_id: string | null;
  previous_employee: EmployeeRef | null;
  assigned_by_user_id: string | null;
  assigned_by_user: ActorRef | null;
  assignment_type: AssignmentType;
  assigned_at: string;
  is_current: boolean;
  reason: string | null;
  notes: string | null;
}

export interface TaskProgressUpdateOut {
  id: string;
  task_id: string;
  progress_percent: number;
  notes: string;
  created_by_user_id: string | null;
  created_by_user: ActorRef | null;
  created_at: string;
}

export interface TaskAttachmentOut {
  id: string;
  task_id: string;
  submission_id: string | null;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  uploaded_by_user_id: string | null;
  uploaded_by_user: ActorRef | null;
  created_at: string;
  download_url: string;
}

export interface TaskSubmissionOut {
  id: string;
  task_id: string;
  submission_number: number;
  submitted_by_user_id: string | null;
  submitted_by_user: ActorRef | null;
  submitted_by_employee_id: string | null;
  submitted_by_employee: EmployeeRef | null;
  submitted_at: string;
  submission_notes: string | null;
  review_status: SubmissionReviewStatus;
  reviewed_by_user_id: string | null;
  reviewed_by_user: ActorRef | null;
  reviewed_at: string | null;
  review_remarks: string | null;
  attachments?: TaskAttachmentOut[];
}

export interface TaskActivityLogOut {
  id: string;
  task_id: string;
  activity_type: TaskActivityType;
  description: string;
  actor_user_id: string | null;
  actor_user: ActorRef | null;
  created_at: string;
}

export interface TaskOut {
  id: string;
  task_code: string;
  title: string;
  description: string | null;
  branch_id: string;
  department_id: string | null;
  assigned_employee_id: string | null;
  session_id: string | null;
  recurrence_rule_id: string | null;
  occurrence_date: string | null;
  priority: TaskPriority;
  status: TaskStatus;
  progress_percent: number;
  is_delegated: boolean;
  start_date: string;
  due_date: string;
  due_time: string | null;
  is_archived: boolean;
  started_at: string | null;
  submitted_at: string | null;
  verified_at: string | null;
  rejected_at: string | null;
  rejection_reason: string | null;
  completion_notes: string | null;
  created_at: string;
  updated_at: string;
  branch: BranchRef;
  department: DepartmentRef | null;
  assigned_employee: EmployeeRef | null;
  session: TaskSessionRef | null;
  assignments: TaskAssignmentOut[];
  progress_updates: TaskProgressUpdateOut[];
  submissions: TaskSubmissionOut[];
  activity_logs: TaskActivityLogOut[];
  attachments?: TaskAttachmentOut[];
}

export interface TaskExecutionCounts {
  total_active: number;
  pending: number;
  in_progress: number;
  submitted_for_verification: number;
  approved: number;
  rejected: number;
  overdue: number;
  delegated: number;
}

export interface DashboardActivityOut {
  id: string;
  task_id: string;
  task_code: string;
  task_title: string;
  activity_type: string;
  description: string;
  actor_name: string | null;
  created_at: string;
}

export interface VerificationQueueItemOut {
  task_id: string;
  task_code: string;
  title: string;
  priority: TaskPriority;
  status: TaskStatus;
  due_date: string;
  submitted_at: string | null;
  submission_number: number;
  attachment_count: number;
  branch: BranchRef;
  department: DepartmentRef | null;
  assigned_employee: EmployeeRef | null;
}

export interface VerificationHistoryItemOut {
  submission_id: string;
  task_id: string;
  task_code: string;
  task_title: string;
  task_status: TaskStatus;
  task_is_archived: boolean;
  submission_number: number;
  submitted_at: string;
  submission_notes: string | null;
  review_status: SubmissionReviewStatus;
  reviewed_at: string | null;
  review_remarks: string | null;
  branch: BranchRef;
  department: DepartmentRef | null;
  assigned_employee: EmployeeRef | null;
  submitted_by_user: ActorRef | null;
  reviewed_by_user: ActorRef | null;
  attachments: TaskAttachmentOut[];
}

export interface AuditLogOut {
  id: string;
  event_type: string;
  entity_type: string;
  entity_id: string | null;
  actor_user_id: string | null;
  actor_email: string | null;
  actor_name: string | null;
  branch_id: string | null;
  department_id: string | null;
  branch: BranchRef | null;
  department: DepartmentRef | null;
  description: string;
  changes_json: Record<string, unknown> | null;
  created_at: string;
}

export interface ExecutionDashboardSummary {
  role_code: string;
  is_employee_view: boolean;
  counts: TaskExecutionCounts;
  attention_tasks: TaskOut[];
  recently_updated_tasks: TaskOut[];
  recent_activities: DashboardActivityOut[];
  recent_verifications?: VerificationHistoryItemOut[];
  recent_audit_logs?: AuditLogOut[];
}

export interface TaskPayload {
  title: string;
  description?: string | null;
  branch_id: string;
  department_id?: string | null;
  clear_department?: boolean;
  assigned_employee_id?: string | null;
  clear_assigned_employee?: boolean;
  session_id?: string | null;
  clear_session?: boolean;
  priority: TaskPriority;
  start_date: string;
  due_date: string;
  due_time?: string | null;
  assignment_notes?: string | null;
}

export interface RecurrenceRuleOut {
  id: string;
  title: string;
  description: string | null;
  branch_id: string;
  department_id: string | null;
  assigned_employee_id: string | null;
  session_id: string | null;
  priority: TaskPriority;
  frequency: RecurrenceFrequency;
  interval_value: number;
  days_of_week: string | null;
  day_of_month: number | null;
  due_time: string | null;
  start_date: string;
  end_date: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  branch: BranchRef;
  department: DepartmentRef | null;
  assigned_employee: EmployeeRef | null;
  session: TaskSessionRef | null;
}

export interface RecurrenceRulePayload {
  title: string;
  description?: string | null;
  branch_id: string;
  department_id?: string | null;
  assigned_employee_id?: string | null;
  session_id?: string | null;
  priority: TaskPriority;
  frequency: RecurrenceFrequency;
  interval_value: number;
  days_of_week?: number[] | null;
  day_of_month?: number | null;
  due_time?: string | null;
  start_date: string;
  end_date?: string | null;
  is_active: boolean;
}

export interface RecurrenceGenerateResponse {
  created_count: number;
  skipped_count: number;
  created_tasks: TaskOut[];
}

export interface ChecklistTemplateItemOut {
  id: string;
  template_id: string;
  title: string;
  description: string | null;
  sort_order: number;
  is_required: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ChecklistTemplateItemPayload {
  title: string;
  description?: string | null;
  sort_order?: number;
  is_required: boolean;
  is_active: boolean;
}

export interface ChecklistTemplateOut {
  id: string;
  code: string;
  title: string;
  description: string | null;
  branch_id: string | null;
  department_id: string | null;
  session_id: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  branch: BranchRef | null;
  department: DepartmentRef | null;
  session: TaskSessionRef | null;
  items: ChecklistTemplateItemOut[];
}

export interface ChecklistTemplatePayload {
  code: string;
  title: string;
  description?: string | null;
  branch_id?: string | null;
  clear_branch?: boolean;
  department_id?: string | null;
  clear_department?: boolean;
  session_id?: string | null;
  clear_session?: boolean;
  is_active: boolean;
  items?: ChecklistTemplateItemPayload[];
}

export interface ChecklistInstanceItemOut {
  id: string;
  instance_id: string;
  template_item_id: string | null;
  title: string;
  description: string | null;
  sort_order: number;
  is_required: boolean;
  is_completed: boolean;
  completed_at: string | null;
  completed_by_user_id: string | null;
  notes: string | null;
}

export interface ChecklistInstanceOut {
  id: string;
  template_id: string;
  branch_id: string;
  department_id: string | null;
  session_id: string | null;
  assigned_employee_id: string | null;
  scheduled_date: string;
  status: ChecklistInstanceStatus;
  created_at: string;
  updated_at: string;
  template: {
    id: string;
    code: string;
    title: string;
    is_active: boolean;
  };
  branch: BranchRef;
  department: DepartmentRef | null;
  session: TaskSessionRef | null;
  assigned_employee: EmployeeRef | null;
  items: ChecklistInstanceItemOut[];
  total_items: number;
  completed_items: number;
  progress_percent: number;
}

export interface ChecklistGeneratePayload {
  template_id: string;
  branch_id?: string | null;
  scheduled_date: string;
  assigned_employee_id?: string | null;
}

export interface TaskQueryParams {
  search?: string;
  branch_id?: string;
  department_id?: string;
  assigned_employee_id?: string;
  session_id?: string;
  priority?: TaskPriority | "";
  status?: TaskStatus | "";
  due_date?: string;
  due_from?: string;
  due_to?: string;
  is_archived?: boolean;
  page?: number;
  page_size?: number;
}

export interface ChecklistQueryParams {
  search?: string;
  branch_id?: string;
  department_id?: string;
  scheduled_date?: string;
  status?: ChecklistInstanceStatus | "";
  is_active?: boolean | "";
  page?: number;
  page_size?: number;
}

export interface VerificationQueueQueryParams {
  search?: string;
  branch_id?: string;
  department_id?: string;
  employee_id?: string;
  priority?: TaskPriority | "";
  submitted_from?: string;
  submitted_to?: string;
  sort_by?: string;
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

export interface VerificationHistoryQueryParams {
  search?: string;
  branch_id?: string;
  department_id?: string;
  employee_id?: string;
  review_status?: SubmissionReviewStatus | "";
  submitted_from?: string;
  submitted_to?: string;
  sort_by?: string;
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}

export interface AuditLogQueryParams {
  search?: string;
  event_type?: string;
  entity_type?: string;
  branch_id?: string;
  department_id?: string;
  date_from?: string;
  date_to?: string;
  sort_order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}
