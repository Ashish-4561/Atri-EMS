import { useCallback, useEffect, useState } from "react";
import { History, Paperclip, Search } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { EvidenceAttachmentList } from "../components/tasks/EvidenceAttachmentList";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { useAuth } from "../context/AuthContext";
import type { BranchOut, DepartmentOut, EmployeeOut } from "../types/organization";
import type {
  SubmissionReviewStatus,
  VerificationHistoryItemOut,
} from "../types/tasks";

export function VerificationHistoryPage() {
  const { user, hasRole } = useAuth();
  const isEmployee = user?.role.code === "employee";
  const canFilterOrg = hasRole("super_admin", "admin", "branch_manager", "department_manager");

  const [items, setItems] = useState<VerificationHistoryItemOut[]>([]);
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
  const [reviewStatus, setReviewStatus] = useState<SubmissionReviewStatus | "">("");
  const [submittedFrom, setSubmittedFrom] = useState("");
  const [submittedTo, setSubmittedTo] = useState("");
  const [sortBy, setSortBy] = useState("submitted_at");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");

  const [inspectItem, setInspectItem] = useState<VerificationHistoryItemOut | null>(null);

  useEffect(() => {
    if (!canFilterOrg) {
      return;
    }
    void Promise.all([
      apiClient.listBranches({ page_size: 100 }),
      apiClient.listDepartments({ page_size: 100 }),
      apiClient.listEmployees({ page_size: 100 }),
    ])
      .then(([b, d, e]) => {
        setBranches(b.items);
        setDepartments(d.items);
        setEmployees(e.items);
      })
      .catch(() => {
        // Optional dropdown filters
      });
  }, [canFilterOrg]);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listVerificationHistory({
        search: search.trim() || undefined,
        branch_id: branchId || undefined,
        department_id: departmentId || undefined,
        employee_id: employeeId || undefined,
        review_status: reviewStatus || undefined,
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
      setError(err instanceof ApiError ? err.message : "Failed to load verification history.");
    } finally {
      setLoading(false);
    }
  }, [
    branchId,
    departmentId,
    employeeId,
    page,
    reviewStatus,
    search,
    sortBy,
    sortOrder,
    submittedFrom,
    submittedTo,
  ]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  return (
    <div className="space-y-6">
      <PageHeader
        icon={History}
        title="Verification History"
        subtitle={
          isEmployee
            ? "Immutable record of your task submissions, reviewer decisions, remarks, and evidence."
            : "Permanent record of all submission decisions, rejection remarks, and reviewers across scoped tasks."
        }
      />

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
            placeholder="Search task, notes or remarks..."
            className="w-full rounded-lg border border-[#E8ECE9] py-2 pr-3 pl-9 text-xs focus:border-[#477A65] focus:outline-none"
          />
        </div>

        <select
          aria-label="Filter by review status"
          value={reviewStatus}
          onChange={(e) => {
            setReviewStatus(e.target.value as SubmissionReviewStatus | "");
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
        >
          <option value="">All Review Decisions</option>
          <option value="pending_review">Pending Review</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </select>

        {canFilterOrg && (
          <>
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
                  {b.name}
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
                  {emp.full_name}
                </option>
              ))}
            </select>
          </>
        )}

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
            <option value="reviewed_at">Sort: Decision Time</option>
            <option value="submission_number">Sort: Submission #</option>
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

      {/* History Table */}
      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
            <thead className="bg-[#F7F8F6] text-[11px] font-semibold tracking-wider text-[#858D88] uppercase">
              <tr>
                <th className="px-4 py-3">Task & Submission</th>
                <th className="px-4 py-3">Scope & Assignee</th>
                <th className="px-4 py-3">Submitted</th>
                <th className="px-4 py-3">Decision</th>
                <th className="px-4 py-3">Reviewer & Remarks</th>
                <th className="px-4 py-3 text-right">Evidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E8ECE9]">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-[#858D88]">
                    Loading verification history...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-[#858D88]">
                    No verification records found for these filters.
                  </td>
                </tr>
              ) : (
                items.map((row) => (
                  <tr key={row.submission_id} className="hover:bg-[#F7F8F6]/60">
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-semibold text-[#252B28]">{row.task_title}</span>
                        {row.task_is_archived && (
                          <span className="rounded bg-[#E8ECE9] px-1.5 py-0.5 text-[10px] font-medium text-[#858D88]">
                            Archived
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-[#858D88]">
                        {row.task_code} • Submission #{row.submission_number}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-[#252B28]">
                        {row.assigned_employee
                          ? row.assigned_employee.full_name
                          : row.submitted_by_user?.full_name || "Unassigned"}
                      </p>
                      <p className="text-[11px] text-[#858D88]">
                        {row.branch.name}
                        {row.department ? ` • ${row.department.name}` : ""}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="text-[#252B28]">
                        {new Date(row.submitted_at).toLocaleString()}
                      </p>
                      {row.submission_notes && (
                        <p className="mt-0.5 max-w-xs truncate text-[11px] text-[#858D88]">
                          {row.submission_notes}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                          row.review_status === "approved"
                            ? "bg-[#477A65]/15 text-[#477A65]"
                            : row.review_status === "rejected"
                            ? "bg-red-50 text-red-700"
                            : "bg-amber-50 text-amber-800"
                        }`}
                      >
                        {row.review_status.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <p className="text-[#252B28]">
                        {row.reviewed_by_user ? row.reviewed_by_user.full_name : "Pending review"}
                      </p>
                      {row.reviewed_at && (
                        <p className="text-[11px] text-[#858D88]">
                          {new Date(row.reviewed_at).toLocaleString()}
                        </p>
                      )}
                      {row.review_remarks && (
                        <p className="mt-0.5 max-w-xs text-[11px] text-[#252B28]">
                          {row.review_remarks}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setInspectItem(row)}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] bg-white px-2.5 py-1.5 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                      >
                        <Paperclip className="h-3.5 w-3.5 text-[#477A65]" />
                        {row.attachments.length} file{row.attachments.length === 1 ? "" : "s"}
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

      {/* Inspect Submission & Evidence Modal */}
      <Modal
        open={Boolean(inspectItem)}
        onClose={() => setInspectItem(null)}
        title={
          inspectItem
            ? `${inspectItem.task_code} — Submission #${inspectItem.submission_number}`
            : "Submission Record"
        }
        subtitle={inspectItem?.task_title}
        maxWidthClass="max-w-2xl"
      >
        {inspectItem && (
          <div className="space-y-4 text-xs">
            <div className="grid gap-3 rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] p-3 sm:grid-cols-2">
              <div>
                <p className="text-[#858D88]">Submitted By</p>
                <p className="mt-0.5 font-medium text-[#252B28]">
                  {inspectItem.submitted_by_user?.full_name || "Unknown"} •{" "}
                  {new Date(inspectItem.submitted_at).toLocaleString()}
                </p>
              </div>
              <div>
                <p className="text-[#858D88]">Reviewer Decision</p>
                <p className="mt-0.5 font-medium text-[#252B28]">
                  {inspectItem.review_status.replace(/_/g, " ")}
                  {inspectItem.reviewed_by_user ? ` by ${inspectItem.reviewed_by_user.full_name}` : ""}
                </p>
              </div>
              {inspectItem.submission_notes && (
                <div className="sm:col-span-2">
                  <p className="text-[#858D88]">Submission Notes</p>
                  <p className="mt-0.5 text-[#252B28]">{inspectItem.submission_notes}</p>
                </div>
              )}
              {inspectItem.review_remarks && (
                <div className="sm:col-span-2">
                  <p className="text-[#858D88]">Review Remarks</p>
                  <p className="mt-0.5 font-medium text-[#252B28]">{inspectItem.review_remarks}</p>
                </div>
              )}
            </div>

            <div>
              <h4 className="mb-2 font-semibold text-[#252B28] uppercase">
                Evidence Attachments ({inspectItem.attachments.length})
              </h4>
              <EvidenceAttachmentList attachments={inspectItem.attachments} />
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
