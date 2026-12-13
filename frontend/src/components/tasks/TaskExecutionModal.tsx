import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Paperclip,
  Play,
  Send,
  Upload,
  UserPlus,
  XCircle,
} from "lucide-react";
import { ApiError, apiClient } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import type { EmployeeOut } from "../../types/organization";
import type { AssignmentType, TaskAttachmentOut, TaskOut } from "../../types/tasks";
import { Modal } from "../ui/Modal";
import { EvidenceAttachmentList } from "./EvidenceAttachmentList";
import { PriorityBadge, TaskStatusBadge } from "./TaskBadges";

const ALLOWED_EVIDENCE_EXTENSIONS = new Set([".jpg", ".jpeg", ".png", ".webp", ".pdf"]);
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

type DetailTab = "execution" | "timeline" | "submissions" | "assignments";

interface TaskExecutionModalProps {
  task: TaskOut | null;
  employees: EmployeeOut[];
  onClose: () => void;
  onTaskUpdated: (updated: TaskOut) => void;
}

export function TaskExecutionModal({
  task,
  employees,
  onClose,
  onTaskUpdated,
}: TaskExecutionModalProps) {
  const { hasRole, user } = useAuth();
  const canManage = hasRole("super_admin", "admin", "branch_manager", "department_manager");

  const [tab, setTab] = useState<DetailTab>("execution");
  const [progressPercent, setProgressPercent] = useState(0);
  const [progressNotes, setProgressNotes] = useState("");
  const [submitNotes, setSubmitNotes] = useState("");
  const [rejectReason, setRejectReason] = useState("");
  const [approveRemarks, setApproveRemarks] = useState("");

  const [delegateEmpId, setDelegateEmpId] = useState("");
  const [delegateType, setDelegateType] = useState<AssignmentType>("delegated");
  const [delegateReason, setDelegateReason] = useState("");

  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploadingEvidence, setUploadingEvidence] = useState(false);

  useEffect(() => {
    if (!task) {
      return;
    }
    setTab("execution");
    setProgressPercent(task.progress_percent);
    setProgressNotes("");
    setSubmitNotes("");
    setRejectReason("");
    setApproveRemarks("");
    setDelegateEmpId("");
    setDelegateType("delegated");
    setDelegateReason("");
    setActionError(null);
    setActionSuccess(null);
  }, [task?.id]);

  if (!task) {
    return null;
  }

  const isClosed = task.status === "approved" || task.status === "cancelled";
  const isSubmitted = task.status === "submitted_for_verification";
  const canExecute = !isClosed && !isSubmitted;
  const isSelfAssigned = task.submissions.some(
    (s) => s.submitted_by_user_id === user?.id && s.review_status === "pending_review"
  );
  const allAttachments: TaskAttachmentOut[] = task.attachments ?? [];

  async function handleEvidenceFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || !task) return;

    const ext = file.name.includes(".") ? `.${file.name.split(".").pop()?.toLowerCase()}` : "";
    if (!ALLOWED_EVIDENCE_EXTENSIONS.has(ext)) {
      setActionError("Invalid file format. Allowed: JPG, JPEG, PNG, WEBP, or PDF.");
      return;
    }
    if (file.size <= 0 || file.size > MAX_UPLOAD_BYTES) {
      setActionError("File must be non-empty and up to 5 MB in size.");
      return;
    }

    setActionError(null);
    setActionSuccess(null);
    setUploadingEvidence(true);
    try {
      await apiClient.uploadTaskAttachment(task.id, file);
      const refreshed = await apiClient.getTask(task.id);
      setActionSuccess(`Uploaded evidence '${file.name}'.`);
      onTaskUpdated(refreshed);
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Failed to upload evidence file.");
    } finally {
      setUploadingEvidence(false);
    }
  }

  const eligibleDelegates = employees.filter((emp) => {
    if (!emp.is_active) return false;
    if (emp.branch_id !== task.branch_id) return false;
    if (task.department_id && emp.department_id !== task.department_id) return false;
    if (emp.id === task.assigned_employee_id) return false;
    return true;
  });

  async function runAction(fn: () => Promise<TaskOut>, successMsg: string) {
    setActionError(null);
    setActionSuccess(null);
    setBusy(true);
    try {
      const updated = await fn();
      setActionSuccess(successMsg);
      setProgressPercent(updated.progress_percent);
      onTaskUpdated(updated);
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  }

  function handleProgressSubmit(e: FormEvent) {
    e.preventDefault();
    if (!task) return;
    void runAction(
      () =>
        apiClient.addTaskProgress(task.id, progressPercent, progressNotes).then((updated) => {
          setProgressNotes("");
          return updated;
        }),
      "Progress and execution note saved."
    );
  }

  function handleSubmitVerification(e: FormEvent) {
    e.preventDefault();
    if (!task) return;
    void runAction(
      () =>
        apiClient.submitTask(task.id, submitNotes || null).then((updated) => {
          setSubmitNotes("");
          return updated;
        }),
      "Task submitted for verification."
    );
  }

  function handleDelegate(e: FormEvent) {
    e.preventDefault();
    if (!task || !delegateEmpId) return;
    void runAction(
      () =>
        apiClient
          .delegateTask(task.id, {
            target_employee_id: delegateEmpId,
            reason: delegateReason,
            assignment_type: delegateType,
          })
          .then((updated) => {
            setDelegateEmpId("");
            setDelegateReason("");
            return updated;
          }),
      "Task ownership updated."
    );
  }

  function handleReject(e: FormEvent) {
    e.preventDefault();
    if (!task) return;
    void runAction(
      () =>
        apiClient.rejectTask(task.id, rejectReason).then((updated) => {
          setRejectReason("");
          return updated;
        }),
      "Task rejected with feedback."
    );
  }

  return (
    <Modal
      open={Boolean(task)}
      onClose={onClose}
      title={task.title}
      subtitle={`${task.task_code} • ${task.branch.name}${
        task.department ? ` • ${task.department.name}` : ""
      }`}
      maxWidthClass="max-w-3xl"
    >
      <div className="space-y-4 text-sm">
        {/* Status & Meta Badges */}
        <div className="flex flex-wrap items-center gap-2">
          <TaskStatusBadge status={task.status} />
          <PriorityBadge priority={task.priority} />
          {task.is_delegated && (
            <span className="rounded-full bg-[#C5A45B]/15 px-2.5 py-0.5 text-xs font-medium text-[#7A6126]">
              Delegated
            </span>
          )}
          {task.session && (
            <span className="inline-flex items-center gap-1 rounded-full border border-[#E8ECE9] bg-[#F7F8F6] px-2.5 py-0.5 text-xs text-[#252B28]">
              <Clock className="h-3 w-3 text-[#858D88]" />
              {task.session.name}
            </span>
          )}
          <span className="ml-auto text-xs font-medium text-[#477A65]">
            Progress: {task.progress_percent}%
          </span>
        </div>

        {/* Progress Bar */}
        <div className="h-2 overflow-hidden rounded-full bg-[#E8ECE9]">
          <div
            className="h-full bg-[#477A65] transition-all"
            style={{ width: `${task.progress_percent}%` }}
          />
        </div>

        {/* Rejection Banner */}
        {task.status === "rejected" && task.rejection_reason && (
          <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-red-800">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="text-xs font-semibold uppercase">Rejection Remarks</p>
              <p className="mt-0.5 text-sm">{task.rejection_reason}</p>
            </div>
          </div>
        )}

        {actionError && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {actionError}
          </div>
        )}
        {actionSuccess && (
          <div className="rounded-lg border border-[#477A65]/30 bg-[#477A65]/10 px-3 py-2 text-xs text-[#477A65]">
            {actionSuccess}
          </div>
        )}

        {/* Section Tabs */}
        <div className="flex flex-wrap gap-1.5 border-b border-[#E8ECE9] pb-2">
          {(
            [
              { id: "execution", label: "Execution & Actions" },
              { id: "timeline", label: `Activity Timeline (${task.activity_logs.length})` },
              { id: "submissions", label: `Submissions (${task.submissions.length})` },
              { id: "assignments", label: `Ownership (${task.assignments.length})` },
            ] as const
          ).map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                tab === t.id
                  ? "bg-[#477A65] text-white"
                  : "bg-[#F7F8F6] text-[#252B28] hover:bg-[#E8ECE9]"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {tab === "execution" && (
          <div className="space-y-4">
            {task.description && (
              <div className="rounded-lg bg-[#F7F8F6] p-3 text-sm text-[#252B28]">
                {task.description}
              </div>
            )}

            <dl className="grid gap-3 text-xs sm:grid-cols-3">
              <div className="rounded-lg border border-[#E8ECE9] p-3">
                <dt className="text-[#858D88]">Current Assignee</dt>
                <dd className="mt-1 font-medium text-[#252B28]">
                  {task.assigned_employee
                    ? `${task.assigned_employee.full_name} (${task.assigned_employee.employee_code})`
                    : "Unassigned"}
                </dd>
              </div>
              <div className="rounded-lg border border-[#E8ECE9] p-3">
                <dt className="text-[#858D88]">Start Date</dt>
                <dd className="mt-1 font-medium text-[#252B28]">{task.start_date}</dd>
              </div>
              <div className="rounded-lg border border-[#E8ECE9] p-3">
                <dt className="text-[#858D88]">Due Date / Time</dt>
                <dd className="mt-1 font-medium text-[#252B28]">
                  {task.due_date}
                  {task.due_time ? ` at ${task.due_time.slice(0, 5)}` : ""}
                </dd>
              </div>
            </dl>

            {/* Start Task */}
            {canExecute && task.status !== "in_progress" && (
              <div className="flex items-center justify-between rounded-xl border border-[#E8ECE9] bg-[#F7F8F6]/60 px-4 py-3">
                <span className="text-xs text-[#252B28]">
                  {task.status === "rejected"
                    ? "Resume work to address the rejection remarks."
                    : "Ready to begin work on this task?"}
                </span>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void runAction(() => apiClient.startTask(task.id), "Task started.")}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#477A65] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
                >
                  <Play className="h-3.5 w-3.5" />
                  Start Task
                </button>
              </div>
            )}

            {/* Progress & Execution Notes */}
            {canExecute && (
              <form
                onSubmit={handleProgressSubmit}
                className="space-y-3 rounded-xl border border-[#E8ECE9] p-4"
              >
                <div className="flex items-center justify-between">
                  <label className="text-xs font-semibold text-[#252B28] uppercase">
                    Record Progress & Execution Notes
                  </label>
                  <span className="text-xs font-semibold text-[#477A65]">{progressPercent}%</span>
                </div>
                <input
                  type="range"
                  aria-label="Progress percentage"
                  min={0}
                  max={100}
                  step={5}
                  value={progressPercent}
                  onChange={(e) => setProgressPercent(Number(e.target.value))}
                  className="w-full accent-[#477A65]"
                />
                <textarea
                  rows={2}
                  required
                  value={progressNotes}
                  onChange={(e) => setProgressNotes(e.target.value)}
                  placeholder="Describe work completed or observations..."
                  className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-xs focus:border-[#477A65] focus:outline-none"
                />
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-lg border border-[#477A65] bg-white px-3.5 py-1.5 text-xs font-medium text-[#477A65] hover:bg-[#477A65]/5 disabled:opacity-60"
                  >
                    Save Progress Note
                  </button>
                </div>
              </form>
            )}

            {/* Evidence Upload & Attachments */}
            <div className="space-y-3 rounded-xl border border-[#E8ECE9] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Paperclip className="h-4 w-4 text-[#477A65]" />
                  <p className="text-xs font-semibold text-[#252B28] uppercase">
                    Evidence Attachments ({allAttachments.length})
                  </p>
                </div>
                {canExecute && (
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#477A65] bg-white px-3 py-1.5 text-xs font-medium text-[#477A65] hover:bg-[#477A65]/5">
                    <Upload className="h-3.5 w-3.5" />
                    {uploadingEvidence ? "Uploading..." : "Upload Proof (JPG/PNG/WEBP/PDF)"}
                    <input
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp,.pdf"
                      disabled={uploadingEvidence || busy}
                      onChange={(e) => void handleEvidenceFileChange(e)}
                      className="hidden"
                    />
                  </label>
                )}
              </div>
              <EvidenceAttachmentList
                attachments={allAttachments}
                emptyText="No evidence files attached yet. Upload photos or PDFs (max 5 MB) before submitting."
              />
            </div>

            {/* Submit / Resubmit for Verification */}
            {canExecute && (
              <form
                onSubmit={handleSubmitVerification}
                className="space-y-3 rounded-xl border border-[#477A65]/30 bg-[#477A65]/5 p-4"
              >
                <p className="text-xs font-semibold text-[#252B28] uppercase">
                  {task.status === "rejected"
                    ? "Resubmit for Verification"
                    : "Submit Completed Task for Verification"}
                </p>
                <textarea
                  rows={2}
                  value={submitNotes}
                  onChange={(e) => setSubmitNotes(e.target.value)}
                  placeholder="Optional completion summary for the verifying manager..."
                  className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs focus:border-[#477A65] focus:outline-none"
                />
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={busy}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#477A65] px-4 py-2 text-xs font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
                  >
                    <Send className="h-3.5 w-3.5" />
                    {task.status === "rejected" ? "Resubmit Task" : "Submit for Verification"}
                  </button>
                </div>
              </form>
            )}

            {/* Manager Verification Controls */}
            {canManage && isSubmitted && (
              isSelfAssigned ? (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                  Reviewers cannot verify or approve their own submitted work. Another authorized manager or administrator must review this submission.
                </div>
              ) : (
              <div className="grid gap-3 rounded-xl border border-[#C5A45B]/40 bg-[#C5A45B]/5 p-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-[#252B28] uppercase">Approve Task</p>
                  <input
                    type="text"
                    value={approveRemarks}
                    onChange={(e) => setApproveRemarks(e.target.value)}
                    placeholder="Approval remarks (optional)"
                    className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
                  />
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      void runAction(
                        () => apiClient.approveTask(task.id, approveRemarks || null),
                        "Task approved and verified."
                      )
                    }
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#477A65] px-3 py-2 text-xs font-medium text-white hover:bg-[#3b6755]"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Approve Submission
                  </button>
                </div>

                <form onSubmit={handleReject} className="space-y-2">
                  <p className="text-xs font-semibold text-red-700 uppercase">Reject Submission</p>
                  <input
                    type="text"
                    required
                    minLength={3}
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    placeholder="Rejection reason (required)..."
                    className="w-full rounded-lg border border-red-200 bg-white px-3 py-2 text-xs"
                  />
                  <button
                    type="submit"
                    disabled={busy}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-red-300 bg-white px-3 py-2 text-xs font-medium text-red-700 hover:bg-red-50"
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    Reject & Return
                  </button>
                </form>
              </div>
              )
            )}

            {/* Manager Delegation Controls */}
            {canManage && !isClosed && (
              <form
                onSubmit={handleDelegate}
                className="space-y-3 rounded-xl border border-[#E8ECE9] p-4"
              >
                <div className="flex items-center gap-2">
                  <UserPlus className="h-4 w-4 text-[#477A65]" />
                  <p className="text-xs font-semibold text-[#252B28] uppercase">
                    Delegate / Reassign Task
                  </p>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <select
                    required
                    aria-label="Target employee for delegation"
                    value={delegateEmpId}
                    onChange={(e) => setDelegateEmpId(e.target.value)}
                    className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
                  >
                    <option value="">Select eligible employee...</option>
                    {eligibleDelegates.map((emp) => (
                      <option key={emp.id} value={emp.id}>
                        {emp.full_name} ({emp.employee_code})
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Delegation type"
                    value={delegateType}
                    onChange={(e) => setDelegateType(e.target.value as AssignmentType)}
                    className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
                  >
                    <option value="delegated">Delegate</option>
                    <option value="reassigned">Reassign</option>
                  </select>
                </div>
                <input
                  type="text"
                  required
                  minLength={3}
                  value={delegateReason}
                  onChange={(e) => setDelegateReason(e.target.value)}
                  placeholder="Reason for delegation/reassignment (required)..."
                  className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-xs"
                />
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={busy || eligibleDelegates.length === 0}
                    className="rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] px-3.5 py-1.5 text-xs font-medium text-[#252B28] hover:bg-[#E8ECE9] disabled:opacity-50"
                  >
                    Confirm Delegation
                  </button>
                </div>
              </form>
            )}
          </div>
        )}

        {tab === "timeline" && (
          <div className="space-y-3">
            {task.activity_logs.length === 0 ? (
              <p className="py-6 text-center text-xs text-[#858D88]">
                No activity logs recorded yet.
              </p>
            ) : (
              <ol className="space-y-2.5 border-l-2 border-[#E8ECE9] pl-4">
                {task.activity_logs.map((act) => (
                  <li key={act.id} className="relative rounded-lg border border-[#E8ECE9] p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="rounded bg-[#477A65]/10 px-2 py-0.5 text-[11px] font-medium text-[#477A65]">
                        {act.activity_type.replace(/_/g, " ")}
                      </span>
                      <span className="text-[11px] text-[#858D88]">
                        {new Date(act.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs text-[#252B28]">{act.description}</p>
                    {act.actor_user && (
                      <p className="mt-1 text-[11px] text-[#858D88]">
                        By {act.actor_user.full_name}
                      </p>
                    )}
                  </li>
                ))}
              </ol>
            )}
          </div>
        )}

        {tab === "submissions" && (
          <div className="space-y-3">
            {task.submissions.length === 0 ? (
              <p className="py-6 text-center text-xs text-[#858D88]">
                No completion submissions recorded yet.
              </p>
            ) : (
              task.submissions.map((sub) => (
                <div key={sub.id} className="rounded-lg border border-[#E8ECE9] p-3.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[#252B28]">
                      Submission #{sub.submission_number}
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-medium ${
                        sub.review_status === "approved"
                          ? "bg-[#477A65]/15 text-[#477A65]"
                          : sub.review_status === "rejected"
                          ? "bg-red-50 text-red-700"
                          : "bg-amber-50 text-amber-800"
                      }`}
                    >
                      {sub.review_status.replace(/_/g, " ")}
                    </span>
                  </div>
                  <p className="mt-1 text-[#858D88]">
                    Submitted {new Date(sub.submitted_at).toLocaleString()}
                    {sub.submitted_by_user ? ` by ${sub.submitted_by_user.full_name}` : ""}
                  </p>
                  {sub.submission_notes && (
                    <p className="mt-1.5 text-[#252B28]">{sub.submission_notes}</p>
                  )}
                  {sub.review_remarks && (
                    <div className="mt-2 rounded bg-[#F7F8F6] p-2 text-[#252B28]">
                      <strong>Review Remarks:</strong> {sub.review_remarks}
                    </div>
                  )}
                  {sub.attachments && sub.attachments.length > 0 && (
                    <div className="mt-2.5">
                      <p className="mb-1 text-[11px] font-semibold text-[#858D88] uppercase">
                        Submitted Evidence ({sub.attachments.length})
                      </p>
                      <EvidenceAttachmentList attachments={sub.attachments} />
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {tab === "assignments" && (
          <div className="space-y-2.5">
            {task.assignments.length === 0 ? (
              <p className="py-6 text-center text-xs text-[#858D88]">No assignment history.</p>
            ) : (
              task.assignments.map((a) => (
                <div key={a.id} className="rounded-lg border border-[#E8ECE9] p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#252B28]">
                      {a.previous_employee
                        ? `${a.previous_employee.full_name} → ${a.employee.full_name}`
                        : a.employee.full_name}
                    </span>
                    <span className="rounded-full bg-[#F7F8F6] px-2 py-0.5 text-[11px] font-medium text-[#477A65]">
                      {a.assignment_type}
                      {a.is_current ? " (current)" : ""}
                    </span>
                  </div>
                  {a.reason && <p className="mt-1 text-[#252B28]">Reason: {a.reason}</p>}
                  <p className="mt-1 text-[#858D88]">
                    {new Date(a.assigned_at).toLocaleString()}
                    {a.assigned_by_user ? ` • By ${a.assigned_by_user.full_name}` : ""}
                  </p>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </Modal>
  );
}
