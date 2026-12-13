import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Archive,
  CalendarDays,
  CheckSquare,
  Columns3,
  Eye,
  List,
  Pencil,
  Plus,
  Repeat,
  Search,
} from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { RecurrencePanel } from "../components/tasks/RecurrencePanel";
import {
  PriorityBadge,
  TASK_PRIORITY_OPTIONS,
  TASK_STATUS_OPTIONS,
  TaskStatusBadge,
} from "../components/tasks/TaskBadges";
import { TaskCalendarView, TaskKanbanBoard } from "../components/tasks/TaskViews";
import { TaskExecutionModal } from "../components/tasks/TaskExecutionModal";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { useAuth } from "../context/AuthContext";
import type { BranchOut, DepartmentOut, EmployeeOut } from "../types/organization";
import type {
  TaskOut,
  TaskPayload,
  TaskPriority,
  TaskSessionOut,
  TaskStatus,
} from "../types/tasks";

type ViewMode = "list" | "kanban" | "calendar" | "recurrence";

const TODAY = () => new Date().toISOString().slice(0, 10);

export function TasksPage() {
  const { hasRole } = useAuth();
  const canManageTasks = hasRole(
    "super_admin",
    "admin",
    "branch_manager",
    "department_manager"
  );

  const [viewMode, setViewMode] = useState<ViewMode>("list");
  const [tasks, setTasks] = useState<TaskOut[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const pageSize = viewMode === "list" ? 10 : 100;

  const [branches, setBranches] = useState<BranchOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentOut[]>([]);
  const [employees, setEmployees] = useState<EmployeeOut[]>([]);
  const [sessions, setSessions] = useState<TaskSessionOut[]>([]);

  const [search, setSearch] = useState("");
  const [branchFilter, setBranchFilter] = useState("");
  const [departmentFilter, setDepartmentFilter] = useState("");
  const [employeeFilter, setEmployeeFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState<TaskPriority | "">("");
  const [statusFilter, setStatusFilter] = useState<TaskStatus | "">("");
  const [dueDateFilter, setDueDateFilter] = useState("");
  const [showArchived, setShowArchived] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<TaskOut | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [branchId, setBranchId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [assignedEmployeeId, setAssignedEmployeeId] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [startDate, setStartDate] = useState(TODAY);
  const [dueDate, setDueDate] = useState(TODAY);
  const [dueTime, setDueTime] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [detailTask, setDetailTask] = useState<TaskOut | null>(null);

  useEffect(() => {
    Promise.allSettled([
      apiClient.listBranches({ page: 1, page_size: 100, is_active: true }),
      apiClient.listDepartments({ page: 1, page_size: 100, is_active: true }),
      apiClient.listEmployees({ page: 1, page_size: 100, is_active: true }),
      apiClient.listSessions(true),
    ]).then(([b, d, e, s]) => {
      if (b.status === "fulfilled") setBranches(b.value.items);
      if (d.status === "fulfilled") setDepartments(d.value.items);
      if (e.status === "fulfilled") setEmployees(e.value.items);
      if (s.status === "fulfilled") setSessions(s.value);
    });
  }, []);

  const loadTasks = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listTasks({
        search: search || undefined,
        branch_id: branchFilter || undefined,
        department_id: departmentFilter || undefined,
        assigned_employee_id: employeeFilter || undefined,
        priority: priorityFilter || undefined,
        status: statusFilter || undefined,
        due_date: dueDateFilter || undefined,
        is_archived: showArchived,
        page,
        page_size: pageSize,
      });
      setTasks(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load tasks.");
    } finally {
      setLoading(false);
    }
  }, [
    search,
    branchFilter,
    departmentFilter,
    employeeFilter,
    priorityFilter,
    statusFilter,
    dueDateFilter,
    showArchived,
    page,
    pageSize,
  ]);

  useEffect(() => {
    if (viewMode !== "recurrence") {
      void loadTasks();
    }
  }, [loadTasks, viewMode]);

  function openCreate() {
    setEditing(null);
    setTitle("");
    setDescription("");
    setBranchId(branches[0]?.id ?? "");
    setDepartmentId("");
    setAssignedEmployeeId("");
    setSessionId(sessions[0]?.id ?? "");
    setPriority("medium");
    setStartDate(TODAY());
    setDueDate(TODAY());
    setDueTime("");
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(t: TaskOut) {
    setEditing(t);
    setTitle(t.title);
    setDescription(t.description ?? "");
    setBranchId(t.branch_id);
    setDepartmentId(t.department_id ?? "");
    setAssignedEmployeeId(t.assigned_employee_id ?? "");
    setSessionId(t.session_id ?? "");
    setPriority(t.priority);
    setStartDate(t.start_date);
    setDueDate(t.due_date);
    setDueTime(t.due_time ? t.due_time.slice(0, 5) : "");
    setFormError(null);
    setFormOpen(true);
  }

  function openDetails(t: TaskOut) {
    setDetailTask(t);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);

    const payload: TaskPayload = {
      title,
      description: description || null,
      branch_id: branchId,
      department_id: departmentId || null,
      clear_department: Boolean(editing && !departmentId),
      assigned_employee_id: assignedEmployeeId || null,
      clear_assigned_employee: Boolean(editing && !assignedEmployeeId),
      session_id: sessionId || null,
      clear_session: Boolean(editing && !sessionId),
      priority,
      start_date: startDate,
      due_date: dueDate,
      due_time: dueTime || null,
    };

    try {
      if (editing) {
        await apiClient.updateTask(editing.id, payload);
      } else {
        await apiClient.createTask(payload);
      }
      setFormOpen(false);
      await loadTasks();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to save task.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleArchive(task: TaskOut) {
    try {
      await apiClient.archiveTask(task.id, !task.is_archived);
      await loadTasks();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update archive status.");
    }
  }

  const eligibleEmployees = employees.filter((emp) => {
    if (branchId && emp.branch_id !== branchId) {
      return false;
    }
    if (departmentId && emp.department_id !== departmentId) {
      return false;
    }
    return true;
  });

  return (
    <div className="space-y-5">
      <PageHeader
        icon={CheckSquare}
        title="Task Management"
        subtitle="Create, schedule, and track branch and department tasks across List, Kanban, and Calendar views."
        action={
          canManageTasks && (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
            >
              <Plus className="h-4 w-4" />
              New Task
            </button>
          )
        }
      />

      {/* View Switcher */}
      <div className="flex flex-wrap items-center gap-2 border-b border-[#E8ECE9] pb-3">
        {(
          [
            { id: "list", label: "List View", icon: List },
            { id: "kanban", label: "Kanban Board", icon: Columns3 },
            { id: "calendar", label: "Calendar View", icon: CalendarDays },
            { id: "recurrence", label: "Recurring Schedules", icon: Repeat },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = viewMode === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setViewMode(tab.id);
                setPage(1);
              }}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                active
                  ? "bg-[#477A65] text-white"
                  : "border border-[#E8ECE9] bg-white text-[#252B28] hover:bg-[#F7F8F6]"
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {viewMode === "recurrence" ? (
        <RecurrencePanel
          branches={branches}
          departments={departments}
          employees={employees}
          sessions={sessions}
          canManage={canManageTasks}
          onGenerated={() => void loadTasks()}
        />
      ) : (
        <>
          {/* Filter Bar */}
          <div className="grid gap-3 rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs sm:grid-cols-2 lg:grid-cols-4">
            <div className="relative sm:col-span-2 lg:col-span-2">
              <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#858D88]" />
              <input
                type="search"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search by task code, title, or description..."
                className="w-full rounded-lg border border-[#E8ECE9] py-2 pr-3 pl-9 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>

            <select
              aria-label="Filter by branch"
              value={branchFilter}
              onChange={(e) => {
                setBranchFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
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
              value={departmentFilter}
              onChange={(e) => {
                setDepartmentFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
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
              value={employeeFilter}
              onChange={(e) => {
                setEmployeeFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
            >
              <option value="">All Employees</option>
              {employees.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.full_name}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by priority"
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

            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value as TaskStatus | "");
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
            >
              <option value="">All Statuses</option>
              {TASK_STATUS_OPTIONS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>

            <div className="flex items-center gap-2">
              <input
                type="date"
                aria-label="Filter by due date"
                value={dueDateFilter}
                onChange={(e) => {
                  setDueDateFilter(e.target.value);
                  setPage(1);
                }}
                className="flex-1 rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
              <label className="inline-flex items-center gap-1.5 text-xs text-[#858D88]">
                <input
                  type="checkbox"
                  checked={showArchived}
                  onChange={(e) => {
                    setShowArchived(e.target.checked);
                    setPage(1);
                  }}
                  className="accent-[#477A65]"
                />
                Archived
              </label>
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {error}
            </div>
          )}

          {loading ? (
            <div className="rounded-xl border border-[#E8ECE9] bg-white p-6 text-sm text-[#858D88]">
              Loading tasks...
            </div>
          ) : viewMode === "kanban" ? (
            <TaskKanbanBoard tasks={tasks} onSelectTask={openDetails} />
          ) : viewMode === "calendar" ? (
            <TaskCalendarView tasks={tasks} onSelectTask={openDetails} />
          ) : (
            <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
              {tasks.length === 0 ? (
                <div className="p-8 text-center text-sm text-[#858D88]">
                  No tasks match your current filters.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                      <tr>
                        <th className="px-5 py-3">Task</th>
                        <th className="px-5 py-3">Branch / Dept</th>
                        <th className="px-5 py-3">Assigned To</th>
                        <th className="px-5 py-3">Priority</th>
                        <th className="px-5 py-3">Due</th>
                        <th className="px-5 py-3">Status</th>
                        <th className="px-5 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E8ECE9]">
                      {tasks.map((t) => (
                        <tr key={t.id} className="hover:bg-[#F7F8F6]/50">
                          <td className="px-5 py-3.5">
                            <code className="text-[11px] font-medium text-[#477A65]">
                              {t.task_code}
                            </code>
                            <p className="font-medium text-[#252B28]">{t.title}</p>
                            {t.session && (
                              <p className="text-xs text-[#858D88]">{t.session.name}</p>
                            )}
                          </td>
                          <td className="px-5 py-3.5 text-xs">
                            <p className="text-[#252B28]">{t.branch.name}</p>
                            <p className="text-[#858D88]">{t.department?.name || "—"}</p>
                          </td>
                          <td className="px-5 py-3.5 text-sm text-[#252B28]">
                            <p>{t.assigned_employee ? t.assigned_employee.full_name : "Unassigned"}</p>
                            {t.is_delegated && (
                              <span className="text-[11px] font-medium text-[#C5A45B]">
                                Delegated
                              </span>
                            )}
                          </td>
                          <td className="px-5 py-3.5">
                            <PriorityBadge priority={t.priority} />
                          </td>
                          <td className="px-5 py-3.5 text-xs text-[#252B28]">
                            {t.due_date}
                            {t.due_time && (
                              <span className="block text-[#858D88]">
                                {t.due_time.slice(0, 5)}
                              </span>
                            )}
                          </td>
                          <td className="px-5 py-3.5">
                            <TaskStatusBadge status={t.status} />
                            <p className="mt-0.5 text-[11px] text-[#858D88]">
                              {t.progress_percent}% complete
                            </p>
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            <div className="inline-flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() => openDetails(t)}
                                className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                              >
                                <Eye className="h-3.5 w-3.5 text-[#858D88]" />
                                View
                              </button>
                              {canManageTasks && (
                                <>
                                  <button
                                    type="button"
                                    onClick={() => openEdit(t)}
                                    className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                                  >
                                    <Pencil className="h-3.5 w-3.5 text-[#858D88]" />
                                    Edit
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => void handleArchive(t)}
                                    className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#858D88] hover:bg-[#F7F8F6] hover:text-[#252B28]"
                                  >
                                    <Archive className="h-3.5 w-3.5" />
                                    {t.is_archived ? "Restore" : "Archive"}
                                  </button>
                                </>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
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
          )}
        </>
      )}

      {/* Create / Edit Task Modal */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? `Edit Task (${editing.task_code})` : "Create Task"}
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">Title *</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">Description</label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Branch *</label>
              <select
                required
                value={branchId}
                onChange={(e) => {
                  setBranchId(e.target.value);
                  setAssignedEmployeeId("");
                }}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="">Select branch</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Department</label>
              <select
                value={departmentId}
                onChange={(e) => {
                  setDepartmentId(e.target.value);
                  setAssignedEmployeeId("");
                }}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="">Any Department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                Assign Employee
              </label>
              <select
                value={assignedEmployeeId}
                onChange={(e) => setAssignedEmployeeId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="">Unassigned</option>
                {eligibleEmployees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.full_name} ({emp.employee_code})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Priority *</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value as TaskPriority)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                {TASK_PRIORITY_OPTIONS.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Session Slot</label>
              <select
                value={sessionId}
                onChange={(e) => setSessionId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="">No Session</option>
                {sessions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Start Date *</label>
              <input
                type="date"
                required
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Due Date *</label>
              <input
                type="date"
                required
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Due Time</label>
              <input
                type="time"
                value={dueTime}
                onChange={(e) => setDueTime(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setFormOpen(false)}
              className="rounded-lg border border-[#E8ECE9] px-4 py-2 text-sm font-medium text-[#252B28]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {submitting ? "Saving..." : editing ? "Save Changes" : "Create Task"}
            </button>
          </div>
        </form>
      </Modal>

      <TaskExecutionModal
        task={detailTask}
        employees={employees}
        onClose={() => setDetailTask(null)}
        onTaskUpdated={(updated) => {
          setDetailTask(updated);
          void loadTasks();
        }}
      />
    </div>
  );
}
