import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Play, Plus, Repeat } from "lucide-react";
import { ApiError, apiClient } from "../../api/client";
import type { BranchOut, DepartmentOut, EmployeeOut } from "../../types/organization";
import type {
  RecurrenceFrequency,
  RecurrenceRuleOut,
  RecurrenceRulePayload,
  TaskPriority,
  TaskSessionOut,
} from "../../types/tasks";
import { Modal } from "../ui/Modal";
import { StatusBadge } from "../ui/StatusBadge";
import { PriorityBadge, TASK_PRIORITY_OPTIONS } from "./TaskBadges";

const WEEKDAYS = [
  { num: 1, label: "Mon" },
  { num: 2, label: "Tue" },
  { num: 3, label: "Wed" },
  { num: 4, label: "Thu" },
  { num: 5, label: "Fri" },
  { num: 6, label: "Sat" },
  { num: 7, label: "Sun" },
];

export function RecurrencePanel({
  branches,
  departments,
  employees,
  sessions,
  canManage,
  onGenerated,
}: {
  branches: BranchOut[];
  departments: DepartmentOut[];
  employees: EmployeeOut[];
  sessions: TaskSessionOut[];
  canManage: boolean;
  onGenerated: () => void;
}) {
  const [rules, setRules] = useState<RecurrenceRuleOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [branchId, setBranchId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [employeeId, setEmployeeId] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [frequency, setFrequency] = useState<RecurrenceFrequency>("daily");
  const [intervalValue, setIntervalValue] = useState(1);
  const [daysOfWeek, setDaysOfWeek] = useState<number[]>([1]);
  const [dayOfMonth, setDayOfMonth] = useState(1);
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [endDate, setEndDate] = useState("");
  const [dueTime, setDueTime] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [genRule, setGenRule] = useState<RecurrenceRuleOut | null>(null);
  const [fromDate, setFromDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [toDate, setToDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 6);
    return d.toISOString().slice(0, 10);
  });
  const [genMessage, setGenMessage] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);

  const loadRules = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listRecurrences({ page: 1, page_size: 50 });
      setRules(res.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load recurrence rules.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRules();
  }, [loadRules]);

  function openCreate() {
    setTitle("");
    setDescription("");
    setBranchId(branches[0]?.id ?? "");
    setDepartmentId("");
    setEmployeeId("");
    setSessionId(sessions[0]?.id ?? "");
    setPriority("medium");
    setFrequency("daily");
    setIntervalValue(1);
    setDaysOfWeek([1]);
    setDayOfMonth(1);
    setEndDate("");
    setDueTime("");
    setFormError(null);
    setCreateOpen(true);
  }

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);

    const payload: RecurrenceRulePayload = {
      title,
      description: description || null,
      branch_id: branchId,
      department_id: departmentId || null,
      assigned_employee_id: employeeId || null,
      session_id: sessionId || null,
      priority,
      frequency,
      interval_value: Number(intervalValue) || 1,
      days_of_week: frequency === "weekly" ? daysOfWeek : null,
      day_of_month: frequency === "monthly" ? dayOfMonth : null,
      due_time: dueTime || null,
      start_date: startDate,
      end_date: endDate || null,
      is_active: true,
    };

    try {
      await apiClient.createRecurrence(payload);
      setCreateOpen(false);
      await loadRules();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to save recurrence rule.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleGenerate(e: FormEvent) {
    e.preventDefault();
    if (!genRule) {
      return;
    }
    setGenerating(true);
    setGenMessage(null);
    try {
      const res = await apiClient.generateRecurrenceTasks(genRule.id, fromDate, toDate);
      setGenMessage(
        `Created ${res.created_count} task(s), skipped ${res.skipped_count} existing occurrence(s).`
      );
      onGenerated();
    } catch (err) {
      setGenMessage(err instanceof ApiError ? err.message : "Failed to generate tasks.");
    } finally {
      setGenerating(false);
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
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
        <div className="flex items-center gap-2.5">
          <Repeat className="h-4 w-4 text-[#477A65]" />
          <div>
            <p className="text-sm font-semibold text-[#252B28]">Recurring Task Schedules</p>
            <p className="text-xs text-[#858D88]">
              Generate Daily, Weekly, or Monthly tasks safely without creating duplicate occurrences.
            </p>
          </div>
        </div>
        {canManage && (
          <button
            type="button"
            onClick={openCreate}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#477A65] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#3b6755]"
          >
            <Plus className="h-3.5 w-3.5" />
            New Recurrence Rule
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        {loading ? (
          <div className="p-6 text-sm text-[#858D88]">Loading recurrence rules...</div>
        ) : rules.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#858D88]">
            No recurring task rules configured yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                <tr>
                  <th className="px-5 py-3">Rule Title</th>
                  <th className="px-5 py-3">Branch / Dept</th>
                  <th className="px-5 py-3">Schedule</th>
                  <th className="px-5 py-3">Priority</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8ECE9]">
                {rules.map((r) => (
                  <tr key={r.id} className="hover:bg-[#F7F8F6]/50">
                    <td className="px-5 py-3.5">
                      <p className="font-medium text-[#252B28]">{r.title}</p>
                      <p className="text-xs text-[#858D88]">
                        {r.assigned_employee ? r.assigned_employee.full_name : "Unassigned"} •{" "}
                        {r.session ? r.session.name : "No session"}
                      </p>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-[#252B28]">
                      <p>{r.branch.name}</p>
                      <p className="text-[#858D88]">{r.department?.name || "All Departments"}</p>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-[#252B28]">
                      <span className="capitalize">{r.frequency}</span> (every {r.interval_value})
                      <p className="text-[#858D88]">
                        From {r.start_date}
                        {r.end_date ? ` to ${r.end_date}` : ""}
                      </p>
                    </td>
                    <td className="px-5 py-3.5">
                      <PriorityBadge priority={r.priority} />
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge active={r.is_active} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      {canManage && (
                        <button
                          type="button"
                          onClick={() => {
                            setGenRule(r);
                            setGenMessage(null);
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#477A65]/30 bg-[#477A65]/10 px-2.5 py-1 text-xs font-medium text-[#477A65] hover:bg-[#477A65]/20"
                        >
                          <Play className="h-3 w-3" />
                          Generate Tasks
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create Recurrence Rule Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create Recurrence Rule"
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">Task Title *</label>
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
              rows={2}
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
                  setEmployeeId("");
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
                  setEmployeeId("");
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
                value={employeeId}
                onChange={(e) => setEmployeeId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="">Unassigned</option>
                {eligibleEmployees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.full_name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Frequency *</label>
              <select
                value={frequency}
                onChange={(e) => setFrequency(e.target.value as RecurrenceFrequency)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
                <option value="monthly">Monthly</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Priority</label>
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
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Session</label>
              <select
                value={sessionId}
                onChange={(e) => setSessionId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="">None</option>
                {sessions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {frequency === "weekly" && (
            <div>
              <p className="mb-1.5 text-xs font-medium text-[#252B28]">Days of Week</p>
              <div className="flex flex-wrap gap-2">
                {WEEKDAYS.map((wd) => (
                  <label
                    key={wd.num}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs"
                  >
                    <input
                      type="checkbox"
                      checked={daysOfWeek.includes(wd.num)}
                      onChange={() =>
                        setDaysOfWeek((prev) =>
                          prev.includes(wd.num)
                            ? prev.filter((x) => x !== wd.num)
                            : [...prev, wd.num]
                        )
                      }
                      className="accent-[#477A65]"
                    />
                    {wd.label}
                  </label>
                ))}
              </div>
            </div>
          )}

          {frequency === "monthly" && (
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-[#252B28]">
                  Day of Month (1–31)
                </label>
                <input
                  type="number"
                  min={1}
                  max={31}
                  value={dayOfMonth}
                  onChange={(e) => setDayOfMonth(Number(e.target.value))}
                  className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#252B28]">
                  Interval (months)
                </label>
                <input
                  type="number"
                  min={1}
                  max={12}
                  value={intervalValue}
                  onChange={(e) => setIntervalValue(Number(e.target.value))}
                  className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
                />
              </div>
            </div>
          )}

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
              <label className="mb-1 block text-xs font-medium text-[#252B28]">End Date</label>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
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
              onClick={() => setCreateOpen(false)}
              className="rounded-lg border border-[#E8ECE9] px-4 py-2 text-sm font-medium text-[#252B28]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {submitting ? "Saving..." : "Create Rule"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Generate Tasks Modal */}
      <Modal
        open={Boolean(genRule)}
        onClose={() => setGenRule(null)}
        title="Generate Recurring Tasks"
        subtitle={genRule?.title}
      >
        <form onSubmit={handleGenerate} className="space-y-4">
          {genMessage && (
            <div className="rounded-lg border border-[#477A65]/30 bg-[#477A65]/10 px-3 py-2 text-sm text-[#477A65]">
              {genMessage}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">From Date *</label>
              <input
                type="date"
                required
                value={fromDate}
                onChange={(e) => setFromDate(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">To Date *</label>
              <input
                type="date"
                required
                value={toDate}
                onChange={(e) => setToDate(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setGenRule(null)}
              className="rounded-lg border border-[#E8ECE9] px-4 py-2 text-sm font-medium text-[#252B28]"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={generating}
              className="rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {generating ? "Generating..." : "Generate Occurrences"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
