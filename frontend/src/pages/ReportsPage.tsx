import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Award,
  BarChart3,
  Building2,
  CheckCircle2,
  CheckSquare,
  ClipboardCheck,
  Clock,
  FolderTree,
  ShieldCheck,
  TrendingUp,
  UserPlus,
  Users,
  Workflow,
} from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ApiError, apiClient } from "../api/client";
import {
  FormulaReferenceBox,
  MIS_CHART_COLORS,
  MisChartCard,
  MisFilterBar,
  MisKpiCard,
} from "../components/reports/MisShared";
import { PriorityBadge, TaskStatusBadge } from "../components/tasks/TaskBadges";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { useAuth } from "../context/AuthContext";
import type { BranchOut, DepartmentOut, EmployeeOut } from "../types/organization";
import type {
  BranchPerformanceReportOut,
  ChecklistReportOut,
  DepartmentPerformanceReportOut,
  EmployeePerformanceReportOut,
  FmsReportOut,
  MisOverviewReportOut,
  ReportDatePreset,
  ReportFilterParams,
  ReportType,
  TaskPerformanceReportOut,
  VerificationReportOut,
} from "../types/reports";

const REPORT_TABS: {
  id: ReportType;
  label: string;
  roles?: Array<"super_admin" | "admin" | "branch_manager" | "department_manager" | "employee">;
}[] = [
  { id: "overview", label: "MIS Overview" },
  { id: "tasks", label: "Task Reports" },
  { id: "employees", label: "Employee Reports" },
  { id: "branches", label: "Branch Reports", roles: ["super_admin", "admin", "branch_manager"] },
  {
    id: "departments",
    label: "Department Reports",
    roles: ["super_admin", "admin", "branch_manager", "department_manager"],
  },
  { id: "checklists", label: "Checklist Reports" },
  {
    id: "verification",
    label: "Verification Reports",
    roles: ["super_admin", "admin", "branch_manager", "department_manager"],
  },
  {
    id: "fms",
    label: "FMS Reports",
    roles: ["super_admin", "admin", "branch_manager", "department_manager"],
  },
];

export function ReportsPage() {
  const { section } = useParams<{ section?: string }>();
  const navigate = useNavigate();
  const { hasRole, user } = useAuth();

  const visibleTabs = REPORT_TABS.filter((t) => !t.roles || hasRole(...t.roles));
  const resolvedTab: ReportType =
    visibleTabs.find((t) => t.id === section)?.id || "overview";

  const isEmployee = user?.role.code === "employee";
  const isDeptManager = user?.role.code === "department_manager";

  const [preset, setPreset] = useState<ReportDatePreset>("this_month");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [branchId, setBranchId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [employeeId, setEmployeeId] = useState("");
  const [priority, setPriority] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);

  const [branches, setBranches] = useState<BranchOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentOut[]>([]);
  const [employees, setEmployees] = useState<EmployeeOut[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [overviewData, setOverviewData] = useState<MisOverviewReportOut | null>(null);
  const [taskData, setTaskData] = useState<TaskPerformanceReportOut | null>(null);
  const [empData, setEmpData] = useState<EmployeePerformanceReportOut | null>(null);
  const [branchData, setBranchData] = useState<BranchPerformanceReportOut | null>(null);
  const [deptData, setDeptData] = useState<DepartmentPerformanceReportOut | null>(null);
  const [checklistData, setChecklistData] = useState<ChecklistReportOut | null>(null);
  const [verificationData, setVerificationData] = useState<VerificationReportOut | null>(null);
  const [fmsData, setFmsData] = useState<FmsReportOut | null>(null);

  useEffect(() => {
    if (isEmployee) return;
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
        // Optional dropdown filters
      });
  }, [isEmployee]);

  const loadReport = useCallback(async () => {
    if (preset === "custom" && (!dateFrom || !dateTo)) {
      return;
    }
    setLoading(true);
    setError(null);

    const params: ReportFilterParams = {
      preset,
      date_from: preset === "custom" ? dateFrom : undefined,
      date_to: preset === "custom" ? dateTo : undefined,
      branch_id: branchId || undefined,
      department_id: departmentId || undefined,
      employee_id: employeeId || undefined,
      priority: priority || undefined,
      status: status || undefined,
      page,
      page_size: 15,
    };

    try {
      if (resolvedTab === "overview") {
        setOverviewData(await apiClient.getMisOverviewReport(params));
      } else if (resolvedTab === "tasks") {
        setTaskData(await apiClient.getTaskReport(params));
      } else if (resolvedTab === "employees") {
        setEmpData(await apiClient.getEmployeeReport(params));
      } else if (resolvedTab === "branches") {
        setBranchData(await apiClient.getBranchReport(params));
      } else if (resolvedTab === "departments") {
        setDeptData(await apiClient.getDepartmentReport(params));
      } else if (resolvedTab === "checklists") {
        setChecklistData(await apiClient.getChecklistReport(params));
      } else if (resolvedTab === "verification") {
        setVerificationData(await apiClient.getVerificationReport(params));
      } else if (resolvedTab === "fms") {
        setFmsData(await apiClient.getFmsReport(params));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load MIS report data.");
    } finally {
      setLoading(false);
    }
  }, [
    branchId,
    dateFrom,
    dateTo,
    departmentId,
    employeeId,
    page,
    preset,
    priority,
    resolvedTab,
    status,
  ]);

  useEffect(() => {
    void loadReport();
  }, [loadReport]);

  function handleFilterPatch(
    patch: Partial<{
      preset: ReportDatePreset;
      dateFrom: string;
      dateTo: string;
      branchId: string;
      departmentId: string;
      employeeId: string;
      priority: string;
      status: string;
    }>
  ) {
    if (patch.preset !== undefined) setPreset(patch.preset);
    if (patch.dateFrom !== undefined) setDateFrom(patch.dateFrom);
    if (patch.dateTo !== undefined) setDateTo(patch.dateTo);
    if (patch.branchId !== undefined) setBranchId(patch.branchId);
    if (patch.departmentId !== undefined) setDepartmentId(patch.departmentId);
    if (patch.employeeId !== undefined) setEmployeeId(patch.employeeId);
    if (patch.priority !== undefined) setPriority(patch.priority);
    if (patch.status !== undefined) setStatus(patch.status);
    setPage(1);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={BarChart3}
        title="Reports & MIS Analytics"
        subtitle="Real-time operational intelligence across branches, departments, employees, tasks, checklists, verification, and FMS flows."
      />

      {/* Navigation Tabs across all 8 MIS modules */}
      <div className="flex flex-wrap gap-1.5 border-b border-[#E8ECE9] pb-3">
        {visibleTabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => {
              setPage(1);
              navigate(t.id === "overview" ? "/reports" : `/reports/${t.id}`);
            }}
            className={`rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
              resolvedTab === t.id
                ? "bg-[#477A65] text-white"
                : "border border-[#E8ECE9] bg-white text-[#252B28] hover:bg-[#F7F8F6]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Filters & Exports */}
      <MisFilterBar
        reportType={resolvedTab}
        preset={preset}
        dateFrom={dateFrom}
        dateTo={dateTo}
        branchId={branchId}
        departmentId={departmentId}
        employeeId={employeeId}
        priority={priority}
        status={status}
        branches={branches}
        departments={departments}
        employees={employees}
        showBranchFilter={!isEmployee}
        showDepartmentFilter={
          !isEmployee && !isDeptManager && resolvedTab !== "branches"
        }
        showEmployeeFilter={
          !isEmployee &&
          (resolvedTab === "tasks" ||
            resolvedTab === "employees" ||
            resolvedTab === "checklists" ||
            resolvedTab === "verification")
        }
        showTaskFilters={resolvedTab === "tasks"}
        onChange={handleFilterPatch}
      />

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading && (
        <div className="rounded-xl border border-[#E8ECE9] bg-white p-8 text-center text-xs text-[#858D88]">
          Generating MIS report from PostgreSQL data...
        </div>
      )}

      {/* MODULE 1: MIS OVERVIEW */}
      {!loading && resolvedTab === "overview" && overviewData && (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
            <MisKpiCard label="Total Branches" value={overviewData.total_branches} icon={Building2} />
            <MisKpiCard
              label="Active Employees"
              value={overviewData.total_active_employees}
              icon={Users}
            />
            <MisKpiCard label="Total Tasks" value={overviewData.total_tasks} icon={CheckSquare} />
            <MisKpiCard label="Pending Tasks" value={overviewData.pending_tasks} icon={Clock} tone="neutral" />
            <MisKpiCard label="In Progress" value={overviewData.in_progress_tasks} icon={Activity} tone="gold" />
            <MisKpiCard label="Submitted" value={overviewData.submitted_tasks} icon={ShieldCheck} tone="gold" />
            <MisKpiCard label="Approved Tasks" value={overviewData.approved_tasks} icon={CheckCircle2} />
            <MisKpiCard label="Rejected Tasks" value={overviewData.rejected_tasks} icon={AlertTriangle} tone="danger" />
            <MisKpiCard label="Overdue Tasks" value={overviewData.overdue_tasks} icon={AlertTriangle} tone="danger" />
            <MisKpiCard label="Delegated Tasks" value={overviewData.delegated_tasks} icon={UserPlus} />
            <MisKpiCard
              label="Checklist Rate"
              value={`${overviewData.checklist_completion_rate}%`}
              icon={ClipboardCheck}
            />
            <MisKpiCard label="Active FMS Flows" value={overviewData.active_fms_flows} icon={Workflow} tone="gold" />
            <MisKpiCard label="Completed FMS" value={overviewData.completed_fms_flows} icon={Workflow} />
            <MisKpiCard label="Overdue FMS Stages" value={overviewData.overdue_fms_stages} icon={AlertTriangle} tone="danger" />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <MisChartCard title="Task Status Distribution" subtitle="Scoped tasks by execution status">
              <ResponsiveContainer width="100%" height={240} minWidth={200}>
                <PieChart>
                  <Pie
                    data={overviewData.task_status_distribution}
                    dataKey="count"
                    nameKey="label"
                    outerRadius={82}
                    label
                  >
                    {overviewData.task_status_distribution.map((_, idx) => (
                      <Cell key={idx} fill={MIS_CHART_COLORS[idx % MIS_CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </MisChartCard>

            <MisChartCard title="Daily Task Completion Trend" subtitle="Scheduled vs completed tasks">
              <ResponsiveContainer width="100%" height={240} minWidth={200}>
                <LineChart data={overviewData.daily_completion_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E8ECE9" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="created_count" name="Scheduled" stroke="#C5A45B" strokeWidth={2} />
                  <Line type="monotone" dataKey="completed_count" name="Approved" stroke="#477A65" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </MisChartCard>

            {overviewData.branch_comparison.length > 0 && (
              <MisChartCard title="Branch Performance Comparison" subtitle="Assigned, approved, and overdue tasks">
                <ResponsiveContainer width="100%" height={240} minWidth={200}>
                  <BarChart data={overviewData.branch_comparison}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E8ECE9" />
                    <XAxis dataKey="branch_name" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="assigned_tasks" name="Assigned" fill="#C5A45B" />
                    <Bar dataKey="completed_tasks" name="Completed" fill="#477A65" />
                    <Bar dataKey="overdue_tasks" name="Overdue" fill="#DC2626" />
                  </BarChart>
                </ResponsiveContainer>
              </MisChartCard>
            )}

            <MisChartCard title="Checklist Completion Trend" subtitle="Daily item completion rate (%)">
              <ResponsiveContainer width="100%" height={240} minWidth={200}>
                <LineChart data={overviewData.checklist_completion_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E8ECE9" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="completion_rate" name="Completion %" stroke="#477A65" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </MisChartCard>
          </div>
          <FormulaReferenceBox formulas={overviewData.formulas} />
        </div>
      )}

      {/* MODULE 2: TASK PERFORMANCE */}
      {!loading && resolvedTab === "tasks" && taskData && (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6">
            <MisKpiCard label="Tasks Created" value={taskData.summary.tasks_created} icon={CheckSquare} />
            <MisKpiCard label="Assigned" value={taskData.summary.tasks_assigned} icon={Users} />
            <MisKpiCard label="Completed / Submitted" value={taskData.summary.tasks_completed} icon={CheckCircle2} tone="gold" />
            <MisKpiCard label="Approved" value={taskData.summary.tasks_approved} icon={CheckCircle2} />
            <MisKpiCard label="Rejected" value={taskData.summary.tasks_rejected} icon={AlertTriangle} tone="danger" />
            <MisKpiCard label="Overdue" value={taskData.summary.tasks_overdue} icon={AlertTriangle} tone="danger" />
            <MisKpiCard label="Completion Rate" value={`${taskData.summary.completion_percentage}%`} icon={TrendingUp} />
            <MisKpiCard
              label="Avg Completion Time"
              value={taskData.summary.avg_completion_hours !== null ? `${taskData.summary.avg_completion_hours}h` : "—"}
              icon={Clock}
            />
            <MisKpiCard
              label="Avg Verification Time"
              value={taskData.summary.avg_verification_hours !== null ? `${taskData.summary.avg_verification_hours}h` : "—"}
              icon={ShieldCheck}
            />
            <MisKpiCard
              label="Repeatedly Rejected"
              value={taskData.summary.repeatedly_rejected_tasks}
              icon={AlertTriangle}
              tone="danger"
            />
            <MisKpiCard label="Delegated" value={taskData.summary.delegated_tasks} icon={UserPlus} />
          </div>

          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-4 py-3">Task</th>
                    <th className="px-4 py-3">Scope & Assignee</th>
                    <th className="px-4 py-3">Priority / Status</th>
                    <th className="px-4 py-3">Due Date</th>
                    <th className="px-4 py-3">Rejections</th>
                    <th className="px-4 py-3">Comp / Ver Hrs</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {taskData.items.map((row) => (
                    <tr key={row.task_id} className="hover:bg-[#F7F8F6]/60">
                      <td className="px-4 py-3">
                        <p className="font-semibold text-[#252B28]">{row.title}</p>
                        <p className="text-[11px] text-[#858D88]">{row.task_code}</p>
                      </td>
                      <td className="px-4 py-3">
                        <p className="font-medium text-[#252B28]">{row.assigned_employee_name || "Unassigned"}</p>
                        <p className="text-[11px] text-[#858D88]">
                          {row.branch_name}
                          {row.department_name ? ` • ${row.department_name}` : ""}
                        </p>
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1.5">
                          <PriorityBadge priority={row.priority as never} />
                          <TaskStatusBadge status={row.status as never} />
                        </div>
                      </td>
                      <td className="px-4 py-3 text-[#252B28]">
                        {row.due_date}
                        {row.is_overdue && (
                          <span className="ml-1.5 rounded bg-red-50 px-1.5 py-0.5 text-[10px] font-medium text-red-700">
                            Overdue
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 font-medium text-[#252B28]">{row.rejection_count}</td>
                      <td className="px-4 py-3 text-[#858D88]">
                        {row.completion_hours !== null ? `${row.completion_hours}h` : "—"} /{" "}
                        {row.verification_hours !== null ? `${row.verification_hours}h` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              pageSize={taskData.page_size}
              total={taskData.total}
              totalPages={taskData.total_pages}
              onPageChange={setPage}
            />
          </div>
          <FormulaReferenceBox formulas={taskData.formulas} />
        </div>
      )}

      {/* MODULE 3: EMPLOYEE PERFORMANCE */}
      {!loading && resolvedTab === "employees" && empData && (
        <div className="space-y-6">
          {empData.items.length > 0 && (
            <MisChartCard
              title="Employee Task Completion Comparison"
              subtitle="Approved vs overdue tasks per employee (filtered scope)"
            >
              <ResponsiveContainer width="100%" height={240} minWidth={200}>
                <BarChart data={empData.items}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E8ECE9" />
                  <XAxis dataKey="employee_name" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="assigned_tasks" name="Assigned" fill="#C5A45B" />
                  <Bar dataKey="approved_tasks" name="Approved" fill="#477A65" />
                  <Bar dataKey="overdue_tasks" name="Overdue" fill="#DC2626" />
                </BarChart>
              </ResponsiveContainer>
            </MisChartCard>
          )}

          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-4 py-3">Employee</th>
                    <th className="px-4 py-3">Branch / Dept</th>
                    <th className="px-4 py-3">Assigned</th>
                    <th className="px-4 py-3">Completed</th>
                    <th className="px-4 py-3">Approved</th>
                    <th className="px-4 py-3">Rejected</th>
                    <th className="px-4 py-3">Pending</th>
                    <th className="px-4 py-3">Overdue</th>
                    <th className="px-4 py-3">Completion %</th>
                    <th className="px-4 py-3">Avg Hrs</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {empData.items.map((r) => (
                    <tr key={r.employee_id} className="hover:bg-[#F7F8F6]/60">
                      <td className="px-4 py-3">
                        <p className="font-semibold text-[#252B28]">{r.employee_name}</p>
                        <p className="text-[11px] text-[#858D88]">{r.employee_code}</p>
                      </td>
                      <td className="px-4 py-3 text-[#252B28]">
                        {r.branch_name}
                        {r.department_name ? ` • ${r.department_name}` : ""}
                      </td>
                      <td className="px-4 py-3">{r.assigned_tasks}</td>
                      <td className="px-4 py-3">{r.completed_tasks}</td>
                      <td className="px-4 py-3 font-medium text-[#477A65]">{r.approved_tasks}</td>
                      <td className="px-4 py-3 text-red-700">{r.rejected_tasks}</td>
                      <td className="px-4 py-3">{r.pending_tasks}</td>
                      <td className="px-4 py-3 text-red-700">{r.overdue_tasks}</td>
                      <td className="px-4 py-3 font-semibold">{r.completion_percentage}%</td>
                      <td className="px-4 py-3 text-[#858D88]">
                        {r.avg_completion_hours !== null ? `${r.avg_completion_hours}h` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              pageSize={empData.page_size}
              total={empData.total}
              totalPages={empData.total_pages}
              onPageChange={setPage}
            />
          </div>
          <FormulaReferenceBox formulas={empData.formulas} />
        </div>
      )}

      {/* MODULE 4: BRANCH PERFORMANCE */}
      {!loading && resolvedTab === "branches" && branchData && (
        <div className="space-y-6">
          <MisChartCard title="Branch Performance Comparison" subtitle="Tasks and FMS flows across branches">
            <ResponsiveContainer width="100%" height={240} minWidth={200}>
              <BarChart data={branchData.items}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E8ECE9" />
                <XAxis dataKey="branch_name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="total_assigned_tasks" name="Assigned Tasks" fill="#C5A45B" />
                <Bar dataKey="completed_tasks" name="Completed Tasks" fill="#477A65" />
                <Bar dataKey="overdue_tasks" name="Overdue Tasks" fill="#DC2626" />
              </BarChart>
            </ResponsiveContainer>
          </MisChartCard>

          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-4 py-3">Branch</th>
                    <th className="px-4 py-3">Employees</th>
                    <th className="px-4 py-3">Assigned</th>
                    <th className="px-4 py-3">Completed</th>
                    <th className="px-4 py-3">Pending</th>
                    <th className="px-4 py-3">Overdue</th>
                    <th className="px-4 py-3">Checklist %</th>
                    <th className="px-4 py-3">Active FMS</th>
                    <th className="px-4 py-3">Completed FMS</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {branchData.items.map((r) => (
                    <tr key={r.branch_id} className="hover:bg-[#F7F8F6]/60">
                      <td className="px-4 py-3">
                        <p className="font-semibold text-[#252B28]">{r.branch_name}</p>
                        <p className="text-[11px] text-[#858D88]">{r.branch_code}</p>
                      </td>
                      <td className="px-4 py-3">{r.total_employees}</td>
                      <td className="px-4 py-3">{r.total_assigned_tasks}</td>
                      <td className="px-4 py-3 font-medium text-[#477A65]">{r.completed_tasks}</td>
                      <td className="px-4 py-3">{r.pending_tasks}</td>
                      <td className="px-4 py-3 text-red-700">{r.overdue_tasks}</td>
                      <td className="px-4 py-3 font-semibold">{r.checklist_completion_rate}%</td>
                      <td className="px-4 py-3">{r.active_fms_flows}</td>
                      <td className="px-4 py-3">{r.completed_fms_flows}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <FormulaReferenceBox formulas={branchData.formulas} />
        </div>
      )}

      {/* MODULE 5: DEPARTMENT PERFORMANCE */}
      {!loading && resolvedTab === "departments" && deptData && (
        <div className="space-y-6">
          <MisChartCard title="Department Performance Comparison" subtitle="Assigned, approved, and overdue counts">
            <ResponsiveContainer width="100%" height={240} minWidth={200}>
              <BarChart data={deptData.items}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E8ECE9" />
                <XAxis dataKey="department_name" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="assigned_tasks" name="Assigned" fill="#C5A45B" />
                <Bar dataKey="approved_tasks" name="Approved" fill="#477A65" />
                <Bar dataKey="overdue_tasks" name="Overdue" fill="#DC2626" />
              </BarChart>
            </ResponsiveContainer>
          </MisChartCard>

          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-4 py-3">Department</th>
                    <th className="px-4 py-3">Employees</th>
                    <th className="px-4 py-3">Assigned</th>
                    <th className="px-4 py-3">Completed</th>
                    <th className="px-4 py-3">Approved</th>
                    <th className="px-4 py-3">Rejected</th>
                    <th className="px-4 py-3">Pending</th>
                    <th className="px-4 py-3">Overdue</th>
                    <th className="px-4 py-3">Avg Hrs</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {deptData.items.map((r) => (
                    <tr key={r.department_id} className="hover:bg-[#F7F8F6]/60">
                      <td className="px-4 py-3">
                        <p className="font-semibold text-[#252B28]">{r.department_name}</p>
                        <p className="text-[11px] text-[#858D88]">{r.department_code}</p>
                      </td>
                      <td className="px-4 py-3">{r.employee_count}</td>
                      <td className="px-4 py-3">{r.assigned_tasks}</td>
                      <td className="px-4 py-3">{r.completed_tasks}</td>
                      <td className="px-4 py-3 font-medium text-[#477A65]">{r.approved_tasks}</td>
                      <td className="px-4 py-3 text-red-700">{r.rejected_tasks}</td>
                      <td className="px-4 py-3">{r.pending_tasks}</td>
                      <td className="px-4 py-3 text-red-700">{r.overdue_tasks}</td>
                      <td className="px-4 py-3 text-[#858D88]">
                        {r.avg_completion_hours !== null ? `${r.avg_completion_hours}h` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <FormulaReferenceBox formulas={deptData.formulas} />
        </div>
      )}

      {/* MODULE 6: CHECKLIST REPORTS */}
      {!loading && resolvedTab === "checklists" && checklistData && (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <MisKpiCard label="Checklist Instances" value={checklistData.summary.total_instances} icon={ClipboardCheck} />
            <MisKpiCard label="Completed Items" value={checklistData.summary.completed_items} icon={CheckCircle2} />
            <MisKpiCard label="Pending Items" value={checklistData.summary.pending_items} icon={Clock} tone="gold" />
            <MisKpiCard label="Completion Rate" value={`${checklistData.summary.completion_rate}%`} icon={TrendingUp} />
            <MisKpiCard label="Missed Occurrences" value={checklistData.summary.missed_occurrences} icon={AlertTriangle} tone="danger" />
          </div>

          <MisChartCard title="Checklist Completion Trend" subtitle="Item completion percentage over time">
            <ResponsiveContainer width="100%" height={240} minWidth={200}>
              <LineChart data={checklistData.daily_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E8ECE9" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="completion_rate" name="Completion %" stroke="#477A65" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </MisChartCard>

          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Checklist</th>
                    <th className="px-4 py-3">Branch / Dept / Assignee</th>
                    <th className="px-4 py-3">Progress</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {checklistData.items.map((row) => (
                    <tr key={row.instance_id} className="hover:bg-[#F7F8F6]/60">
                      <td className="px-4 py-3">{row.scheduled_date}</td>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-[#252B28]">{row.template_title}</p>
                        <p className="text-[11px] text-[#858D88]">{row.template_code}</p>
                      </td>
                      <td className="px-4 py-3">
                        {row.branch_name}
                        {row.department_name ? ` • ${row.department_name}` : ""}
                        {row.assigned_employee_name ? ` • ${row.assigned_employee_name}` : ""}
                      </td>
                      <td className="px-4 py-3 font-medium">
                        {row.completed_items}/{row.total_items} ({row.completion_rate}%)
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded-full bg-[#F7F8F6] px-2 py-0.5 font-medium capitalize">
                          {row.status.replace(/_/g, " ")}
                        </span>
                        {row.is_missed && (
                          <span className="ml-1.5 rounded bg-red-50 px-1.5 py-0.5 text-[10px] font-medium text-red-700">
                            Missed
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              pageSize={checklistData.page_size}
              total={checklistData.total}
              totalPages={checklistData.total_pages}
              onPageChange={setPage}
            />
          </div>
          <FormulaReferenceBox formulas={checklistData.formulas} />
        </div>
      )}

      {/* MODULE 7: VERIFICATION REPORTS */}
      {!loading && resolvedTab === "verification" && verificationData && (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <MisKpiCard label="Waiting Verification" value={verificationData.summary.waiting_for_verification} icon={Clock} tone="gold" />
            <MisKpiCard label="Approved Submissions" value={verificationData.summary.approved_submissions} icon={CheckCircle2} />
            <MisKpiCard label="Rejected Submissions" value={verificationData.summary.rejected_submissions} icon={AlertTriangle} tone="danger" />
            <MisKpiCard
              label="Avg Verification Hrs"
              value={
                verificationData.summary.avg_verification_hours !== null
                  ? `${verificationData.summary.avg_verification_hours}h`
                  : "—"
              }
              icon={ShieldCheck}
            />
            <MisKpiCard label="Repeated Rejections" value={verificationData.summary.repeated_rejection_tasks} icon={AlertTriangle} tone="danger" />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
              <h3 className="mb-3 text-sm font-semibold text-[#252B28]">Reviewer Verification Activity</h3>
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-3 py-2">Reviewer</th>
                    <th className="px-3 py-2">Approved</th>
                    <th className="px-3 py-2">Rejected</th>
                    <th className="px-3 py-2">Avg Hrs</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {verificationData.reviewer_activity.map((r, i) => (
                    <tr key={i}>
                      <td className="px-3 py-2 font-medium">{r.reviewer_name}</td>
                      <td className="px-3 py-2 text-[#477A65]">{r.approved_count}</td>
                      <td className="px-3 py-2 text-red-700">{r.rejected_count}</td>
                      <td className="px-3 py-2">{r.avg_verification_hours ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
              <h3 className="mb-3 text-sm font-semibold text-[#252B28]">Branch & Department Verification Breakdown</h3>
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-3 py-2">Branch / Dept</th>
                    <th className="px-3 py-2">Pending</th>
                    <th className="px-3 py-2">Approved</th>
                    <th className="px-3 py-2">Rejected</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {verificationData.by_branch_department.map((row, i) => (
                    <tr key={i}>
                      <td className="px-3 py-2 font-medium">
                        {row.branch_name}
                        {row.department_name ? ` • ${row.department_name}` : ""}
                      </td>
                      <td className="px-3 py-2">{row.pending_review}</td>
                      <td className="px-3 py-2 text-[#477A65]">{row.approved_count}</td>
                      <td className="px-3 py-2 text-red-700">{row.rejected_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <FormulaReferenceBox formulas={verificationData.formulas} />
        </div>
      )}

      {/* MODULE 8: FMS REPORTS */}
      {!loading && resolvedTab === "fms" && fmsData && (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-8">
            <MisKpiCard label="Total Flows" value={fmsData.summary.total_flows} icon={Workflow} />
            <MisKpiCard label="Active Flows" value={fmsData.summary.active_flows} icon={Activity} tone="gold" />
            <MisKpiCard label="Completed Flows" value={fmsData.summary.completed_flows} icon={CheckCircle2} />
            <MisKpiCard label="On Hold" value={fmsData.summary.on_hold_flows} icon={Clock} tone="neutral" />
            <MisKpiCard label="Cancelled" value={fmsData.summary.cancelled_flows} icon={AlertTriangle} tone="danger" />
            <MisKpiCard label="Overdue Flows" value={fmsData.summary.overdue_flows} icon={AlertTriangle} tone="danger" />
            <MisKpiCard label="Overdue Stages" value={fmsData.summary.overdue_stages} icon={AlertTriangle} tone="danger" />
            <MisKpiCard
              label="Avg Completion"
              value={
                fmsData.summary.avg_flow_completion_hours !== null
                  ? `${fmsData.summary.avg_flow_completion_hours}h`
                  : "—"
              }
              icon={Award}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <MisChartCard title="FMS Flow Status Distribution" subtitle="Real flow status counts">
              <ResponsiveContainer width="100%" height={240} minWidth={200}>
                <PieChart>
                  <Pie
                    data={fmsData.status_distribution}
                    dataKey="count"
                    nameKey="label"
                    outerRadius={82}
                    label
                  >
                    {fmsData.status_distribution.map((_, idx) => (
                      <Cell key={idx} fill={MIS_CHART_COLORS[idx % MIS_CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </MisChartCard>

            <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
              <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold text-[#252B28]">
                <FolderTree className="h-4 w-4 text-[#477A65]" />
                Workflow Template Usage & Stage Summary
              </h3>
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold text-[#858D88] uppercase">
                  <tr>
                    <th className="px-3 py-2">Template</th>
                    <th className="px-3 py-2">Category</th>
                    <th className="px-3 py-2">Flows</th>
                    <th className="px-3 py-2">Completed</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {fmsData.by_template.map((t) => (
                    <tr key={t.template_code}>
                      <td className="px-3 py-2 font-medium">{t.template_name}</td>
                      <td className="px-3 py-2">{t.category}</td>
                      <td className="px-3 py-2">{t.total_flows}</td>
                      <td className="px-3 py-2 text-[#477A65]">{t.completed_flows}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <FormulaReferenceBox formulas={fmsData.formulas} />
        </div>
      )}
    </div>
  );
}
