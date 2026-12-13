import { useCallback, useEffect, useState } from "react";
import { Eye, FileText, Search, ShieldAlert } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import type { BranchOut, DepartmentOut } from "../types/organization";
import type { AuditLogOut } from "../types/tasks";

const ENTITY_TYPES = [
  { value: "", label: "All Entities" },
  { value: "user", label: "Users & Auth" },
  { value: "branch", label: "Branches" },
  { value: "department", label: "Departments" },
  { value: "designation", label: "Designations" },
  { value: "employee", label: "Employees" },
  { value: "task", label: "Tasks" },
  { value: "task_attachment", label: "Evidence Attachments" },
  { value: "checklist_template", label: "Checklist Templates" },
  { value: "checklist_instance", label: "Daily Checklists" },
  { value: "task_session", label: "Task Sessions" },
  { value: "recurrence_rule", label: "Recurrence Rules" },
];

export function AuditLogsPage() {
  const [items, setItems] = useState<AuditLogOut[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [branches, setBranches] = useState<BranchOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentOut[]>([]);

  const [search, setSearch] = useState("");
  const [eventType, setEventType] = useState("");
  const [entityType, setEntityType] = useState("");
  const [branchId, setBranchId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sortOrder, setSortOrder] = useState<"desc" | "asc">("desc");

  const [selectedLog, setSelectedLog] = useState<AuditLogOut | null>(null);

  useEffect(() => {
    void Promise.all([
      apiClient.listBranches({ page_size: 100 }),
      apiClient.listDepartments({ page_size: 100 }),
    ])
      .then(([b, d]) => {
        setBranches(b.items);
        setDepartments(d.items);
      })
      .catch(() => {
        // Optional dropdown filters
      });
  }, []);

  const loadAuditLogs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listAuditLogs({
        search: search.trim() || undefined,
        event_type: eventType.trim() || undefined,
        entity_type: entityType || undefined,
        branch_id: branchId || undefined,
        department_id: departmentId || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        sort_order: sortOrder,
        page,
        page_size: 20,
      });
      setItems(res.items);
      setTotal(res.total);
      setTotalPages(Math.max(1, res.total_pages));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load audit logs.");
    } finally {
      setLoading(false);
    }
  }, [branchId, dateFrom, dateTo, departmentId, entityType, eventType, page, search, sortOrder]);

  useEffect(() => {
    void loadAuditLogs();
  }, [loadAuditLogs]);

  return (
    <div className="space-y-6">
      <PageHeader
        icon={FileText}
        title="Audit Logs"
        subtitle="Immutable chronological audit trail across authentication, organization updates, tasks, checklists, evidence, and verifications."
      />

      <div className="flex items-center gap-2 rounded-xl border border-[#C5A45B]/40 bg-[#C5A45B]/5 px-4 py-2.5 text-xs text-[#252B28]">
        <ShieldAlert className="h-4 w-4 shrink-0 text-[#C5A45B]" />
        <span>
          Audit records are append-only and read-only. Credentials, passwords, tokens, and secrets are never recorded.
        </span>
      </div>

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
            placeholder="Search actor, event or description..."
            className="w-full rounded-lg border border-[#E8ECE9] py-2 pr-3 pl-9 text-xs focus:border-[#477A65] focus:outline-none"
          />
        </div>

        <input
          type="text"
          aria-label="Filter by event type"
          value={eventType}
          onChange={(e) => {
            setEventType(e.target.value);
            setPage(1);
          }}
          placeholder="Event type (e.g. task.approved)"
          className="rounded-lg border border-[#E8ECE9] px-3 py-2 text-xs focus:border-[#477A65] focus:outline-none"
        />

        <select
          aria-label="Filter by entity type"
          value={entityType}
          onChange={(e) => {
            setEntityType(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
        >
          {ENTITY_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>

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

        <input
          type="date"
          aria-label="Date from"
          value={dateFrom}
          onChange={(e) => {
            setDateFrom(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] px-3 py-2 text-xs"
        />

        <input
          type="date"
          aria-label="Date to"
          value={dateTo}
          onChange={(e) => {
            setDateTo(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] px-3 py-2 text-xs"
        />

        <select
          aria-label="Sort order"
          value={sortOrder}
          onChange={(e) => setSortOrder(e.target.value as "asc" | "desc")}
          className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
        >
          <option value="desc">Newest First</option>
          <option value="asc">Oldest First</option>
        </select>
      </div>

      {/* Audit Logs Table */}
      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
            <thead className="bg-[#F7F8F6] text-[11px] font-semibold tracking-wider text-[#858D88] uppercase">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Scope</th>
                <th className="px-4 py-3">Description</th>
                <th className="px-4 py-3 text-right">Diff</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E8ECE9]">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-[#858D88]">
                    Loading audit trail...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-[#858D88]">
                    No audit log entries match the selected filters.
                  </td>
                </tr>
              ) : (
                items.map((entry) => (
                  <tr key={entry.id} className="hover:bg-[#F7F8F6]/60">
                    <td className="px-4 py-3 whitespace-nowrap text-[#858D88]">
                      {new Date(entry.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-flex rounded bg-[#477A65]/10 px-2 py-0.5 font-mono text-[11px] font-medium text-[#477A65]">
                        {entry.event_type}
                      </span>
                      <p className="mt-0.5 text-[10px] text-[#858D88] uppercase">
                        {entry.entity_type}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-[#252B28]">
                        {entry.actor_name || "System"}
                      </p>
                      {entry.actor_email && (
                        <p className="text-[11px] text-[#858D88]">{entry.actor_email}</p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <p className="text-[#252B28]">{entry.branch?.name || "Global"}</p>
                      {entry.department && (
                        <p className="text-[11px] text-[#858D88]">{entry.department.name}</p>
                      )}
                    </td>
                    <td className="max-w-md px-4 py-3 text-[#252B28]">{entry.description}</td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedLog(entry)}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] bg-white px-2.5 py-1.5 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                      >
                        <Eye className="h-3.5 w-3.5 text-[#477A65]" />
                        Inspect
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
          pageSize={20}
          total={total}
          totalPages={totalPages}
          onPageChange={setPage}
        />
      </div>

      {/* Audit Detail Modal */}
      <Modal
        open={Boolean(selectedLog)}
        onClose={() => setSelectedLog(null)}
        title={selectedLog ? `Audit Event: ${selectedLog.event_type}` : "Audit Event"}
        subtitle={selectedLog ? new Date(selectedLog.created_at).toLocaleString() : undefined}
        maxWidthClass="max-w-2xl"
      >
        {selectedLog && (
          <div className="space-y-4 text-xs">
            <dl className="grid gap-3 rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] p-3.5 sm:grid-cols-2">
              <div>
                <dt className="text-[#858D88]">Actor</dt>
                <dd className="mt-0.5 font-medium text-[#252B28]">
                  {selectedLog.actor_name || "System"}
                  {selectedLog.actor_email ? ` (${selectedLog.actor_email})` : ""}
                </dd>
              </div>
              <div>
                <dt className="text-[#858D88]">Target Entity</dt>
                <dd className="mt-0.5 font-mono text-[#252B28]">
                  {selectedLog.entity_type}
                  {selectedLog.entity_id ? ` • ${selectedLog.entity_id}` : ""}
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-[#858D88]">Description</dt>
                <dd className="mt-0.5 text-[#252B28]">{selectedLog.description}</dd>
              </div>
            </dl>

            <div>
              <p className="mb-1.5 font-semibold text-[#252B28] uppercase">
                Sanitized Change Payload
              </p>
              {selectedLog.changes_json ? (
                <pre className="max-h-80 overflow-auto rounded-lg border border-[#E8ECE9] bg-[#252B28] p-3 font-mono text-[11px] text-[#F7F8F6]">
                  {JSON.stringify(selectedLog.changes_json, null, 2)}
                </pre>
              ) : (
                <p className="rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] p-3 text-[#858D88]">
                  No field-level change payload recorded for this event.
                </p>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
