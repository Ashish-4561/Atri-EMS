import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Briefcase, Play, Search } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { PriorityBadge, TASK_PRIORITY_OPTIONS, TaskStatusBadge } from "../components/tasks/TaskBadges";
import { TaskExecutionModal } from "../components/tasks/TaskExecutionModal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import type { EmployeeOut } from "../types/organization";
import type { TaskOut, TaskPriority, TaskStatus } from "../types/tasks";

const STATUS_TABS: { value: TaskStatus | ""; label: string }[] = [
  { value: "", label: "All Assigned" },
  { value: "pending", label: "Pending" },
  { value: "in_progress", label: "In Progress" },
  { value: "submitted_for_verification", label: "Submitted" },
  { value: "rejected", label: "Rejected" },
  { value: "approved", label: "Approved" },
];

export function MyTasksPage() {
  const [tasks, setTasks] = useState<TaskOut[]>([]);
  const [employees, setEmployees] = useState<EmployeeOut[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [statusTab, setStatusTab] = useState<TaskStatus | "">("");
  const [priorityFilter, setPriorityFilter] = useState<TaskPriority | "">("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedTask, setSelectedTask] = useState<TaskOut | null>(null);

  useEffect(() => {
    apiClient
      .listEmployees({ page: 1, page_size: 100, is_active: true })
      .then((res) => setEmployees(res.items))
      .catch(() => {});
  }, []);

  const loadMyTasks = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listTasks({
        search: search || undefined,
        status: statusTab || undefined,
        priority: priorityFilter || undefined,
        is_archived: false,
        page,
        page_size: pageSize,
      });
      setTasks(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load your tasks.");
    } finally {
      setLoading(false);
    }
  }, [search, statusTab, priorityFilter, page]);

  useEffect(() => {
    void loadMyTasks();
  }, [loadMyTasks]);

  async function quickStart(taskId: string) {
    try {
      const updated = await apiClient.startTask(taskId);
      setTasks((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start task.");
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        icon={Briefcase}
        title="My Task Workspace"
        subtitle="Execute assigned tasks, log progress notes, and submit completed work for verification."
      />

      <div className="flex flex-wrap gap-2 border-b border-[#E8ECE9] pb-3">
        {STATUS_TABS.map((t) => (
          <button
            key={t.label}
            type="button"
            onClick={() => {
              setStatusTab(t.value);
              setPage(1);
            }}
            className={`rounded-lg px-3.5 py-2 text-xs font-medium transition-colors ${
              statusTab === t.value
                ? "bg-[#477A65] text-white"
                : "border border-[#E8ECE9] bg-white text-[#252B28] hover:bg-[#F7F8F6]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#858D88]" />
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search your tasks..."
            className="w-full rounded-lg border border-[#E8ECE9] py-2 pr-3 pl-9 text-sm focus:border-[#477A65] focus:outline-none"
          />
        </div>

        <select
          aria-label="Filter priority"
          value={priorityFilter}
          onChange={(e) => {
            setPriorityFilter(e.target.value as TaskPriority | "");
            setPage(1);
          }}
          className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
        >
          <option value="">All Priorities</option>
          {TASK_PRIORITY_OPTIONS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        {loading ? (
          <div className="p-6 text-sm text-[#858D88]">Loading your tasks...</div>
        ) : tasks.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#858D88]">
            No tasks found in this view.
          </div>
        ) : (
          <div className="divide-y divide-[#E8ECE9]">
            {tasks.map((t) => (
              <div
                key={t.id}
                className="flex flex-wrap items-center justify-between gap-4 px-5 py-4 hover:bg-[#F7F8F6]/50"
              >
                <div className="min-w-0 flex-1 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <code className="rounded bg-[#F7F8F6] px-2 py-0.5 text-xs font-medium text-[#477A65]">
                      {t.task_code}
                    </code>
                    <p className="font-medium text-[#252B28]">{t.title}</p>
                    <TaskStatusBadge status={t.status} />
                    <PriorityBadge priority={t.priority} />
                  </div>
                  <p className="text-xs text-[#858D88]">
                    {t.branch.name}
                    {t.department ? ` • ${t.department.name}` : ""}
                    {t.session ? ` • ${t.session.name}` : ""} • Due: {t.due_date}
                  </p>
                  {t.status === "rejected" && t.rejection_reason && (
                    <div className="inline-flex items-center gap-1.5 rounded-lg bg-red-50 px-2.5 py-1 text-xs text-red-700">
                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                      <span>Rejection remark: {t.rejection_reason}</span>
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-4">
                  <div className="w-28">
                    <div className="mb-1 flex justify-between text-[11px] text-[#858D88]">
                      <span>Progress</span>
                      <span className="font-medium text-[#252B28]">{t.progress_percent}%</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-[#E8ECE9]">
                      <div
                        className="h-full bg-[#477A65]"
                        style={{ width: `${t.progress_percent}%` }}
                      />
                    </div>
                  </div>

                  {t.status === "pending" && (
                    <button
                      type="button"
                      onClick={() => void quickStart(t.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-[#477A65] bg-white px-3 py-1.5 text-xs font-medium text-[#477A65] hover:bg-[#477A65]/5"
                    >
                      <Play className="h-3.5 w-3.5" />
                      Start
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => setSelectedTask(t)}
                    className="rounded-lg bg-[#477A65] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#3b6755]"
                  >
                    Open Workspace
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
        <Pagination
          page={page}
          pageSize={pageSize}
          total={total}
          totalPages={totalPages}
          onPageChange={setPage}
        />
      </div>

      <TaskExecutionModal
        task={selectedTask}
        employees={employees}
        onClose={() => setSelectedTask(null)}
        onTaskUpdated={(updated) => {
          setSelectedTask(updated);
          void loadMyTasks();
        }}
      />
    </div>
  );
}
