import type { ChecklistInstanceStatus, TaskPriority, TaskStatus } from "../../types/tasks";

const PRIORITY_STYLES: Record<TaskPriority, { label: string; classes: string }> = {
  low: { label: "Low", classes: "border border-[#E8ECE9] bg-[#F7F8F6] text-[#858D88]" },
  medium: { label: "Medium", classes: "bg-[#477A65]/10 text-[#477A65]" },
  high: { label: "High", classes: "bg-[#C5A45B]/20 text-[#7A6126]" },
  critical: { label: "Critical", classes: "bg-red-50 text-red-700 border border-red-200" },
};

const STATUS_STYLES: Record<TaskStatus, { label: string; classes: string }> = {
  pending: { label: "Pending", classes: "border border-[#E8ECE9] bg-[#F7F8F6] text-[#252B28]" },
  in_progress: { label: "In Progress", classes: "bg-[#C5A45B]/15 text-[#7A6126]" },
  submitted_for_verification: {
    label: "Submitted for Verification",
    classes: "bg-amber-50 text-amber-800 border border-amber-200",
  },
  approved: { label: "Approved", classes: "bg-[#477A65]/15 text-[#477A65]" },
  rejected: { label: "Rejected", classes: "bg-red-50 text-red-700 border border-red-200" },
  overdue: { label: "Overdue", classes: "bg-red-100 text-red-800" },
  cancelled: { label: "Cancelled", classes: "bg-[#F7F8F6] text-[#858D88] line-through" },
};

const CHECKLIST_STATUS_STYLES: Record<ChecklistInstanceStatus, { label: string; classes: string }> =
  {
    pending: { label: "Pending", classes: "border border-[#E8ECE9] bg-[#F7F8F6] text-[#252B28]" },
    in_progress: { label: "In Progress", classes: "bg-[#C5A45B]/15 text-[#7A6126]" },
    completed: { label: "Completed", classes: "bg-[#477A65]/15 text-[#477A65]" },
  };

export function PriorityBadge({ priority }: { priority: TaskPriority }) {
  const cfg = PRIORITY_STYLES[priority];
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cfg.classes}`}>
      {cfg.label}
    </span>
  );
}

export function TaskStatusBadge({ status }: { status: TaskStatus }) {
  const cfg = STATUS_STYLES[status];
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cfg.classes}`}>
      {cfg.label}
    </span>
  );
}

export function ChecklistStatusBadge({ status }: { status: ChecklistInstanceStatus }) {
  const cfg = CHECKLIST_STATUS_STYLES[status];
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cfg.classes}`}>
      {cfg.label}
    </span>
  );
}

export const TASK_STATUS_OPTIONS: { value: TaskStatus; label: string }[] = [
  { value: "pending", label: "Pending" },
  { value: "in_progress", label: "In Progress" },
  { value: "submitted_for_verification", label: "Submitted for Verification" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "overdue", label: "Overdue" },
  { value: "cancelled", label: "Cancelled" },
];

export const TASK_PRIORITY_OPTIONS: { value: TaskPriority; label: string }[] = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
];
