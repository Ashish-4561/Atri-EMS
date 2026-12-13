import type { BranchRef, DepartmentRef, EmployeeRef } from "./organization";
import type { RoleCode } from "./auth";
import type { ActorRef, TaskPriority } from "./tasks";

export type FmsFlowCategory =
  | "repair"
  | "hallmarking"
  | "custom_order"
  | "stock_transfer"
  | "general";

export type FmsFlowStatus = "in_progress" | "completed" | "on_hold" | "cancelled";

export type FmsStageStatus = "pending" | "in_progress" | "completed" | "skipped";

export type FmsFormFieldType = "text" | "number" | "date" | "dropdown" | "checkbox" | "file";

export interface FmsFormFieldSchema {
  key: string;
  label: string;
  field_type: FmsFormFieldType;
  required: boolean;
  options?: string[];
}

export interface FmsStageTemplatePayload {
  step_order: number;
  name: string;
  description?: string | null;
  owner_role_code?: RoleCode | null;
  department_id?: string | null;
  sla_hours: number;
  requires_evidence: boolean;
  form_fields_json: FmsFormFieldSchema[];
}

export interface FmsFlowTemplateCreatePayload {
  code: string;
  name: string;
  category: FmsFlowCategory;
  description?: string | null;
  branch_id?: string | null;
  is_active: boolean;
  stages: FmsStageTemplatePayload[];
}

export interface FmsStageTemplateOut {
  id: string;
  template_id: string;
  step_order: number;
  name: string;
  description: string | null;
  owner_role_code: RoleCode | null;
  department_id: string | null;
  department: DepartmentRef | null;
  sla_hours: number;
  requires_evidence: boolean;
  form_fields_json: FmsFormFieldSchema[];
}

export interface FmsFlowTemplateOut {
  id: string;
  code: string;
  name: string;
  category: FmsFlowCategory;
  description: string | null;
  branch_id: string | null;
  branch: BranchRef | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  stages: FmsStageTemplateOut[];
}

export interface FmsStageAttachmentOut {
  id: string;
  flow_instance_id: string;
  stage_instance_id: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  uploaded_by_user_id: string | null;
  uploaded_by_user: ActorRef | null;
  created_at: string;
  download_url: string;
}

export interface FmsStageInstanceOut {
  id: string;
  flow_instance_id: string;
  stage_template_id: string | null;
  step_order: number;
  name: string;
  description: string | null;
  owner_role_code: RoleCode | null;
  department_id: string | null;
  department: DepartmentRef | null;
  assigned_employee_id: string | null;
  assigned_employee: EmployeeRef | null;
  sla_hours: number;
  due_at: string | null;
  status: FmsStageStatus;
  requires_evidence: boolean;
  form_schema_json: FmsFormFieldSchema[];
  form_data_json: Record<string, unknown>;
  handoff_notes: string | null;
  started_at: string | null;
  completed_at: string | null;
  completed_by_user_id: string | null;
  completed_by_user: ActorRef | null;
  attachments: FmsStageAttachmentOut[];
  is_overdue: boolean;
}

export interface FmsFlowInstanceOut {
  id: string;
  flow_number: string;
  template_id: string;
  template: {
    id: string;
    code: string;
    name: string;
    category: FmsFlowCategory;
  };
  title: string;
  reference_code: string | null;
  customer_or_vendor: string | null;
  notes: string | null;
  priority: TaskPriority;
  branch_id: string;
  branch: BranchRef;
  department_id: string | null;
  department: DepartmentRef | null;
  current_stage_order: number | null;
  status: FmsFlowStatus;
  started_at: string;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  stages: FmsStageInstanceOut[];
  attachments: FmsStageAttachmentOut[];
  total_stages_count: number;
  completed_stages_count: number;
  progress_percent: number;
}

export interface FmsFlowInstanceCreatePayload {
  template_id: string;
  title: string;
  reference_code?: string | null;
  customer_or_vendor?: string | null;
  notes?: string | null;
  priority: TaskPriority;
  branch_id: string;
  department_id?: string | null;
  stage_assignments?: Record<number, string | null>;
}

export interface FmsFlowQueryParams {
  search?: string;
  template_id?: string;
  category?: FmsFlowCategory | "";
  branch_id?: string;
  department_id?: string;
  status?: FmsFlowStatus | "";
  page?: number;
  page_size?: number;
}
