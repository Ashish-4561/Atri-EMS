import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  CheckCircle2,
  ClipboardCheck,
  History,
  Paperclip,
  Search,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import { ApiError, apiClient } from "../api/client";
import { EvidenceAttachmentList } from "../components/tasks/EvidenceAttachmentList";
import {
  PriorityBadge,
  TASK_PRIORITY_OPTIONS,
  TaskStatusBadge,
} from "../components/tasks/TaskBadges";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { useAuth } from "../context/AuthContext";
import type { BranchOut, DepartmentOut, EmployeeOut } from "../types/organization";
import type {
  TaskOut,
  TaskPriority,
  VerificationQueueItemOut,
} from "../types/tasks";

export function VerificationPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<VerificationQueueItemOut[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [branches, setBranches] = useState<BranchOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentOut[]>([]);
  const [employees, setEmployees] = useState<EmployeeOut[]>([]);

  const [search, setSearch] = useState("");
  const [branchId, setBranchId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [employeeId, setEmployeeId] = useState("");
  const [priority, setPriority] = useState<TaskPriority | "">("");
  const [submittedFrom, setSubmittedFrom] = useState("");
  const [submittedTo, setSubmittedTo] = useState("");
  const [sortBy, setSortBy] = useState("submitted_at");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");

  const [selectedTask, setSelectedTask] = useState<TaskOut | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [approveRemarks, setApproveRemarks] = useState("");
  const [rejectReason, setRejectReason] = useState("");
  const [actionBusy, setActionBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionBanner, setActionBanner] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      apiClient.listBranches({ page_size: 100 }),
      apiClient.listDepartments({ page_size: 100 }),
      apiClient.listEmployees({ page_size: 100, is_active: true }),
    ])
      .then(([b, d, e]) => {
        setBranches(b.items);
        setDepartments(d.items);
        setEmployees(e.items);
      })
      .catch(() => {
        // Metadata load failures do not block core queue display.
      });
  }, []);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listVerificationQueue({
        search: search.trim() || undefined,
        branch_id: branchId || undefined,
        department_id: departmentId || undefined,
        employee_id: employeeId || undefined,
        priority: priority || undefined,
        submitted_from: submittedFrom || undefined,
        submitted_to: submittedTo || undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
        page,
        page_size: 15,
      });
      setItems(res.items);
      setTotal(res.total);
      setTotalPages(Math.max(1, res.total_pages));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load verification queue.");
    } finally {
      setLoading(false);
    }
  }, [
    branchId,
    departmentId,
    employeeId,
    page,
    priority,
    search,
    sortBy,
    sortOrder,
    submittedFrom,
    submittedTo,
  ]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  async function openReviewModal(taskId: string) {
    setDetailLoading(true);
    setActionError(null);
    setApproveRemarks("");
    setRejectReason("");
    try {
      const fullTask = await apiClient.getTask(taskId);
      setSelectedTask(fullTask);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load task verification details.");
    } finally {
      setDetailLoading(false);
    }
  }

  async function handleApprove() {
    if (!selectedTask) return;
    setActionError(null);
    setActionBusy(true);
    try {
      const updated = await apiClient.approveTask(selectedTask.id, approveRemarks.trim() || null);
      setActionBanner(`Approved ${updated.task_code} (${updated.title}).`);
      setSelectedTask(null);
      await loadQueue();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Failed to approve submission.");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleReject(e: FormEvent) {
    e.preventDefault();
    if (!selectedTask) return;
    setActionError(null);
    setActionBusy(true);
    try {
      const updated = await apiClient.rejectTask(selectedTask.id, rejectReason.trim());
      setActionBanner(`Rejected ${updated.task_code} and returned to employee.`);
      setSelectedTask(null);
      await loadQueue();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Failed to reject submission.");
    } finally {
      setActionBusy(false);
    }
  }

  const isSelfSubmission = Boolean(
    selectedTask &&
      selectedTask.submissions.some(
        (s) => s.submitted_by_user_id === user?.id && s.review_status === "pending_review"
      )
  );

  return (
    <div className="space-y-6">
      <PageHeader
        icon={ShieldCheck}
        title="Verification Queue"
        subtitle="Review submitted employee tasks, inspect evidence, and record approval or rejection decisions."
        action={
          <Link
            to="/verification-history"
            className="inline-flex items-center gap-2 rounded-lg border border-[#E8ECE9] bg-white px-3.5 py-2 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
          >
            <History className="h-4 w-4 text-[#477A65]" />
            Verification History
          </Link>
        }
      />

      {actionBanner && (
        <div className="flex items-center justify-between rounded-xl border border-[#477A65]/30 bg-[#477A65]/10 px-4 py-3 text-sm text-[#477A65]">
          <span>{actionBanner}</span>
          <button
            type="button"
            onClick={() => setActionBanner(null)}
            className="text-xs font-medium underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Search & Filters */}
      <div className="grid gap-3 rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-[#858D88]" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search task code or title..."
            className="w-full rounded-lg border border-[#E8ECE9] py-2 pr-3 pl-9 text-xs focus:border-[#477A65] focus:outline-none"
          />
        </div>

        <select
          aria-label="Filter by branch"
          value={branchId}
          onChange={(e) => {
            setBranchId(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
        >
          <option value="">All Branches</option>
          {branches.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name} ({b.code})
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by department"
          value={departmentId}
          onChange={(e) => {
            setDepartmentId(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
        >
          <option value="">All Departments</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by employee"
          value={employeeId}
          onChange={(e) => {
            setEmployeeId(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
        >
          <option value="">All Employees</option>
          {employees.map((emp) => (
            <option key={emp.id} value={emp.id}>
              {emp.full_name} ({emp.employee_code})
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by priority"
          value={priority}
          onChange={(e) => {
            setPriority(e.target.value as TaskPriority | "");
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
        >
          <option value="">All Priorities</option>
          {TASK_PRIORITY_OPTIONS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>

        <input
          type="date"
          aria-label="Submitted from date"
          value={submittedFrom}
          onChange={(e) => {
            setSubmittedFrom(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] px-3 py-2 text-xs"
        />

        <input
          type="date"
          aria-label="Submitted to date"
          value={submittedTo}
          onChange={(e) => {
            setSubmittedTo(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] px-3 py-2 text-xs"
        />

        <div className="flex gap-2">
          <select
            aria-label="Sort field"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="flex-1 rounded-lg border border-[#E8ECE9] bg-white px-2.5 py-2 text-xs"
          >
            <option value="submitted_at">Sort: Submitted Time</option>
            <option value="due_date">Sort: Due Date</option>
            <option value="priority">Sort: Priority</option>
            <option value="title">Sort: Title</option>
          </select>
          <select
            aria-label="Sort order"
            value={sortOrder}
            onChange={(e) => setSortOrder(e.target.value as "asc" | "desc")}
            className="rounded-lg border border-[#E8ECE9] bg-white px-2.5 py-2 text-xs"
          >
            <option value="desc">Desc</option>
            <option value="asc">Asc</option>
          </select>
        </div>
      </div>

      {/* Queue Table */}
      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
            <thead className="bg-[#F7F8F6] text-[11px] font-semibold tracking-wider text-[#858D88] uppercase">
              <tr>
                <th className="px-4 py-3">Task</th>
                <th className="px-4 py-3">Employee</th>
                <th className="px-4 py-3">Branch / Dept</th>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Submission</th>
                <th className="px-4 py-3">Due Date</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E8ECE9]">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-[#858D88]">
                    Loading verification queue...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-[#858D88]">
                    No submitted tasks awaiting verification match the current filters.
                  </td>
                </tr>
              ) : (
                items.map((item) => (
                  <tr key={item.task_id} className="hover:bg-[#F7F8F6]/60">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-[#252B28]">{item.title}</p>
                      <p className="text-[11px] text-[#858D88]">{item.task_code}</p>
                    </td>
                    <td className="px-4 py-3 text-[#252B28]">
                      {item.assigned_employee
                        ? `${item.assigned_employee.full_name} (${item.assigned_employee.employee_code})`
                        : "Unassigned"}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-[#252B28]">{item.branch.name}</p>
                      {item.department && (
                        <p className="text-[11px] text-[#858D88]">{item.department.name}</p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <PriorityBadge priority={item.priority} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1.5 font-medium text-[#252B28]">
                        <span>Submission #{item.submission_number}</span>
                        {item.attachment_count > 0 && (
                          <span className="inline-flex items-center gap-0.5 rounded bg-[#477A65]/10 px-1.5 py-0.5 text-[10px] text-[#477A65]">
                            <Paperclip className="h-2.5 w-2.5" />
                            {item.attachment_count}
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-[#858D88]">
                        {item.submitted_at
                          ? new Date(item.submitted_at).toLocaleString()
                          : "—"}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-[#252B28]">{item.due_date}</td>
                    <td className="px-4 py-3">
                      <TaskStatusBadge status={item.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        disabled={detailLoading}
                        onClick={() => void openReviewModal(item.task_id)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-[#477A65] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#3b6755] disabled:opacity-50"
                      >
                        <ClipboardCheck className="h-3.5 w-3.5" />
                        Review
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <Pagination
          page={page}
          pageSize={15}
          total={total}
          totalPages={totalPages}
          onPageChange={setPage}
        />
      </div>

      {/* Detailed Task Verification Modal */}
      <Modal
        open={Boolean(selectedTask)}
        onClose={() => setSelectedTask(null)}
        title={selectedTask ? `Verify: ${selectedTask.title}` : "Task Verification"}
        subtitle={
          selectedTask
            ? `${selectedTask.task_code} • ${selectedTask.branch.name}${
                selectedTask.department ? ` • ${selectedTask.department.name}` : ""
              }`
            : undefined
        }
        maxWidthClass="max-w-4xl"
      >
        {selectedTask && (
          <div className="space-y-5 text-xs">
            {actionError && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-red-700">
                {actionError}
              </div>
            )}

            {/* Task Instructions & Summary */}
            <div className="grid gap-3 rounded-xl border border-[#E8ECE9] bg-[#F7F8F6]/70 p-4 sm:grid-cols-3">
              <div>
                <p className="text-[11px] text-[#858D88] uppercase">Assigned Employee</p>
                <p className="mt-1 font-medium text-[#252B28]">
                  {selectedTask.assigned_employee
                    ? `${selectedTask.assigned_employee.full_name} (${selectedTask.assigned_employee.employee_code})`
                    : "Unassigned"}
                </p>
              </div>
              <div>
                <p className="text-[11px] text-[#858D88] uppercase">Schedule & Priority</p>
                <p className="mt-1 font-medium text-[#252B28]">
                  Due {selectedTask.due_date}
                  {selectedTask.session ? ` • ${selectedTask.session.name}` : ""}
                </p>
              </div>
              <div className="flex items-center justify-end gap-2">
                <PriorityBadge priority={selectedTask.priority} />
                <TaskStatusBadge status={selectedTask.status} />
              </div>
              {selectedTask.description && (
                <div className="border-t border-[#E8ECE9] pt-3 sm:col-span-3">
                  <p className="text-[11px] font-semibold text-[#858D88] uppercase">
                    Task Instructions
                  </p>
                  <p className="mt-1 whitespace-pre-wrap text-sm text-[#252B28]">
                    {selectedTask.description}
                  </p>
                </div>
              )}
            </div>

            {/* Evidence Attachments */}
            <div className="space-y-2">
              <h4 className="text-xs font-semibold text-[#252B28] uppercase">
                Submitted Evidence Attachments ({selectedTask.attachments?.length ?? 0})
              </h4>
              <EvidenceAttachmentList attachments={selectedTask.attachments ?? []} />
            </div>

            {/* Progress Notes & History */}
            <div className="grid gap-4 lg:grid-cols-2">
              <div className="space-y-2 rounded-xl border border-[#E8ECE9] p-3.5">
                <h4 className="text-xs font-semibold text-[#252B28] uppercase">
                  Execution Notes & Progress ({selectedTask.progress_updates.length})
                </h4>
                {selectedTask.progress_updates.length === 0 ? (
                  <p className="text-[#858D88]">No progress notes recorded.</p>
                ) : (
                  <ul className="max-h-52 space-y-2 overflow-y-auto">
                    {selectedTask.progress_updates.map((upd) => (
                      <li key={upd.id} className="rounded-lg bg-[#F7F8F6] p-2.5">
                        <div className="flex justify-between font-medium text-[#252B28]">
                          <span>{upd.progress_percent}% completed</span>
                          <span className="text-[11px] text-[#858D88]">
                            {new Date(upd.created_at).toLocaleString()}
                          </span>
                        </div>
                        <p className="mt-1 text-[#252B28]">{upd.notes}</p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="space-y-2 rounded-xl border border-[#E8ECE9] p-3.5">
                <h4 className="text-xs font-semibold text-[#252B28] uppercase">
                  Submission & Previous Review History ({selectedTask.submissions.length})
                </h4>
                {selectedTask.submissions.length === 0 ? (
                  <p className="text-[#858D88]">No submission history.</p>
                ) : (
                  <ul className="max-h-52 space-y-2 overflow-y-auto">
                    {selectedTask.submissions.map((sub) => (
                      <li key={sub.id} className="rounded-lg bg-[#F7F8F6] p-2.5">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-[#252B28]">
                            Submission #{sub.submission_number}
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-medium uppercase ${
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
                        <p className="mt-0.5 text-[11px] text-[#858D88]">
                          {new Date(sub.submitted_at).toLocaleString()}
                          {sub.submitted_by_user ? ` • ${sub.submitted_by_user.full_name}` : ""}
                        </p>
                        {sub.submission_notes && (
                          <p className="mt-1 text-[#252B28]">{sub.submission_notes}</p>
                        )}
                        {sub.review_remarks && (
                          <p className="mt-1 rounded bg-white p-1.5 text-[11px] text-red-700">
                            <strong>Reviewer Remarks:</strong> {sub.review_remarks}
                          </p>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>

            {/* Reviewer Decision Controls */}
            {isSelfSubmission ? (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                You are assigned to or submitted this task. Per verification controls, reviewers cannot approve or reject their own work.
              </div>
            ) : (
              <div className="grid gap-4 rounded-xl border border-[#C5A45B]/40 bg-[#C5A45B]/5 p-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <p className="font-semibold text-[#252B28] uppercase">Approve Verification</p>
                  <input
                    type="text"
                    value={approveRemarks}
                    onChange={(e) => setApproveRemarks(e.target.value)}
                    placeholder="Optional verification remarks..."
                    className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
                  />
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => void handleApprove()}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#477A65] px-4 py-2 text-xs font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    Approve Submission
                  </button>
                </div>

                <form onSubmit={(e) => void handleReject(e)} className="space-y-2">
                  <p className="font-semibold text-red-700 uppercase">Reject with Remarks</p>
                  <input
                    type="text"
                    required
                    minLength={3}
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    placeholder="Mandatory rejection reason..."
                    className="w-full rounded-lg border border-red-200 bg-white px-3 py-2 text-xs"
                  />
                  <button
                    type="submit"
                    disabled={actionBusy}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-red-300 bg-white px-4 py-2 text-xs font-medium text-red-700 hover:bg-red-50 disabled:opacity-60"
                  >
                    <XCircle className="h-4 w-4" />
                    Reject & Return for Rework
                  </button>
                </form>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
