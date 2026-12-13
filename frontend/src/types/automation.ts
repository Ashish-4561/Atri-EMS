import type { BranchRef, DepartmentRef } from "./organization";
import type { RoleCode } from "./auth";
import type { ActorRef } from "./tasks";

export type NotificationCategory =
  | "tasks"
  | "checklists"
  | "verification"
  | "fms"
  | "escalation"
  | "system";

export interface NotificationOut {
  id: string;
  recipient_user_id: string;
  notification_type: string;
  category: NotificationCategory;
  title: string;
  message: string;
  entity_type: string | null;
  entity_id: string | null;
  is_mandatory: boolean;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationPreferenceOut {
  id: string;
  user_id: string;
  email_enabled: boolean;
  in_app_enabled: boolean;
  notify_task_events: boolean;
  notify_checklist_events: boolean;
  notify_verification_events: boolean;
  notify_fms_events: boolean;
  notify_reminders: boolean;
  updated_at: string;
}

export interface AutomationJobOut {
  id: string;
  job_key: string;
  name: string;
  description: string | null;
  is_enabled: boolean;
  interval_minutes: number;
  run_at_time: string | null;
  timezone_name: string;
  config_json: Record<string, unknown>;
  last_run_at: string | null;
  next_run_at: string | null;
  last_status: string | null;
  last_error: string | null;
  updated_at: string;
}

export interface AutomationJobRunOut {
  id: string;
  job_id: string;
  job_key: string;
  triggered_by: string;
  triggered_by_user_id: string | null;
  triggered_by_user: ActorRef | null;
  status: string;
  started_at: string;
  finished_at: string | null;
  items_processed: number;
  notifications_sent: number;
  summary_message: string | null;
  error_detail: string | null;
}

export type EscalationTriggerType =
  | "overdue_task"
  | "pending_verification"
  | "overdue_checklist"
  | "overdue_fms_stage";

export interface EscalationRuleOut {
  id: string;
  code: string;
  name: string;
  trigger_type: EscalationTriggerType;
  delay_hours: number;
  target_role_code: RoleCode | null;
  target_user_id: string | null;
  target_user: ActorRef | null;
  branch_id: string | null;
  branch: BranchRef | null;
  department_id: string | null;
  department: DepartmentRef | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface EscalationEventOut {
  id: string;
  rule_id: string;
  rule: { id: string; code: string; name: string; trigger_type: string } | null;
  entity_type: string;
  entity_id: string;
  notified_user_id: string | null;
  notified_user: ActorRef | null;
  status: string;
  summary: string;
  escalated_at: string;
  resolved_at: string | null;
}

export interface EmailDeliveryLogOut {
  id: string;
  recipient_email: string;
  recipient_user_id: string | null;
  template_key: string;
  subject: string;
  status: string;
  error_message: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface SmtpStatusOut {
  configured: boolean;
  smtp_host: string | null;
  smtp_port: number | null;
  from_email: string | null;
  business_timezone: string;
  scheduler_enabled: boolean;
}

