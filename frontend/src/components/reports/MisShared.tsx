import { useState, type ReactNode } from "react";
import { Download, FileSpreadsheet, FileText, Info } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { ApiError, apiClient } from "../../api/client";
import type { BranchOut, DepartmentOut, EmployeeOut } from "../../types/organization";
import type {
  ReportDatePreset,
  ReportExportFormat,
  ReportFilterParams,
  ReportType,
} from "../../types/reports";
import { TASK_PRIORITY_OPTIONS, TASK_STATUS_OPTIONS } from "../tasks/TaskBadges";

export const DATE_PRESETS: { value: ReportDatePreset; label: string }[] = [
  { value: "today", label: "Today" },
  { value: "yesterday", label: "Yesterday" },
  { value: "this_week", label: "This Week" },
  { value: "this_month", label: "This Month" },
  { value: "previous_month", label: "Previous Month" },
  { value: "custom", label: "Custom Range" },
  { value: "all", label: "All Dates" },
];

export const MIS_CHART_COLORS = [
  "#477A65",
  "#C5A45B",
  "#252B28",
  "#858D88",
  "#D97706",
  "#DC2626",
  "#3B82F6",
];

interface MisKpiCardProps {
  label: string;
  value: string | number;
  icon: LucideIcon;
  tone?: "primary" | "gold" | "danger" | "neutral";
  hint?: string;
}

export function MisKpiCard({
  label,
  value,
  icon: Icon,
  tone = "primary",
  hint,
}: MisKpiCardProps) {
  const iconColor =
    tone === "gold"
      ? "text-[#C5A45B]"
      : tone === "danger"
      ? "text-red-600"
      : tone === "neutral"
      ? "text-[#858D88]"
      : "text-[#477A65]";

  return (
    <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
      <div className="flex items-center justify-between gap-2 text-xs text-[#858D88]">
        <span className="truncate font-medium">{label}</span>
        <Icon className={`h-4 w-4 shrink-0 ${iconColor}`} />
      </div>
      <p className="mt-2 text-2xl font-semibold text-[#252B28]">{value}</p>
      {hint && <p className="mt-0.5 text-[11px] text-[#858D88]">{hint}</p>}
    </div>
  );
}

interface MisChartCardProps {
  title: string;
  subtitle?: string;
  children: ReactNode;
}

export function MisChartCard({ title, subtitle, children }: MisChartCardProps) {
  return (
    <div className="rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs">
      <div className="mb-3 border-b border-[#E8ECE9] pb-2.5">
        <h3 className="text-sm font-semibold text-[#252B28]">{title}</h3>
        {subtitle && <p className="mt-0.5 text-[11px] text-[#858D88]">{subtitle}</p>}
      </div>
      <div className="h-64 w-full">{children}</div>
    </div>
  );
}

interface MisFilterBarProps {
  reportType: ReportType;
  preset: ReportDatePreset;
  dateFrom: string;
  dateTo: string;
  branchId: string;
  departmentId: string;
  employeeId: string;
  priority: string;
  status: string;
  branches: BranchOut[];
  departments: DepartmentOut[];
  employees: EmployeeOut[];
  showBranchFilter?: boolean;
  showDepartmentFilter?: boolean;
  showEmployeeFilter?: boolean;
  showTaskFilters?: boolean;
  onChange: (patch: Partial<{
    preset: ReportDatePreset;
    dateFrom: string;
    dateTo: string;
    branchId: string;
    departmentId: string;
    employeeId: string;
    priority: string;
    status: string;
  }>) => void;
}

export function MisFilterBar({
  reportType,
  preset,
  dateFrom,
  dateTo,
  branchId,
  departmentId,
  employeeId,
  priority,
  status,
  branches,
  departments,
  employees,
  showBranchFilter = true,
  showDepartmentFilter = true,
  showEmployeeFilter = false,
  showTaskFilters = false,
  onChange,
}: MisFilterBarProps) {
  const [exporting, setExporting] = useState<ReportExportFormat | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  async function handleExport(format: ReportExportFormat) {
    setExportError(null);
    setExporting(format);
    try {
      const params: ReportFilterParams = {
        preset,
        date_from: preset === "custom" ? dateFrom || undefined : undefined,
        date_to: preset === "custom" ? dateTo || undefined : undefined,
        branch_id: branchId || undefined,
        department_id: departmentId || undefined,
        employee_id: employeeId || undefined,
        priority: priority || undefined,
        status: status || undefined,
      };
      const blob = await apiClient.exportReportBlob(reportType, format, params);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `dhanraj_${reportType}_report_${new Date().toISOString().slice(0, 10)}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError(err instanceof ApiError ? err.message : "Failed to export report.");
    } finally {
      setExporting(null);
    }
  }

  return (
    <div className="space-y-2 rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="grid flex-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          <select
            aria-label="Date preset filter"
            value={preset}
            onChange={(e) => onChange({ preset: e.target.value as ReportDatePreset })}
            className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
          >
            {DATE_PRESETS.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>

          {preset === "custom" && (
            <>
              <input
                type="date"
                aria-label="Custom start date"
                value={dateFrom}
                onChange={(e) => onChange({ dateFrom: e.target.value })}
                className="rounded-lg border border-[#E8ECE9] px-3 py-2 text-xs"
              />
              <input
                type="date"
                aria-label="Custom end date"
                value={dateTo}
                onChange={(e) => onChange({ dateTo: e.target.value })}
                className="rounded-lg border border-[#E8ECE9] px-3 py-2 text-xs"
              />
            </>
          )}

          {showBranchFilter && (
            <select
              aria-label="Filter by branch"
              value={branchId}
              onChange={(e) => onChange({ branchId: e.target.value })}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
            >
              <option value="">All Branches</option>
              {branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          )}

          {showDepartmentFilter && (
            <select
              aria-label="Filter by department"
              value={departmentId}
              onChange={(e) => onChange({ departmentId: e.target.value })}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          )}

          {showEmployeeFilter && (
            <select
              aria-label="Filter by employee"
              value={employeeId}
              onChange={(e) => onChange({ employeeId: e.target.value })}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
            >
              <option value="">All Employees</option>
              {employees.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.full_name} ({emp.employee_code})
                </option>
              ))}
            </select>
          )}

          {showTaskFilters && (
            <>
              <select
                aria-label="Filter by priority"
                value={priority}
                onChange={(e) => onChange({ priority: e.target.value })}
                className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
              >
                <option value="">All Priorities</option>
                {TASK_PRIORITY_OPTIONS.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
              <select
                aria-label="Filter by task status"
                value={status}
                onChange={(e) => onChange({ status: e.target.value })}
                className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
              >
                <option value="">All Statuses</option>
                {TASK_STATUS_OPTIONS.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
            </>
          )}
        </div>

        {/* Export Controls */}
        <div className="flex shrink-0 flex-wrap items-center gap-1.5">
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => void handleExport("csv")}
            className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] px-2.5 py-2 text-xs font-medium text-[#252B28] hover:bg-[#E8ECE9] disabled:opacity-50"
          >
            <Download className="h-3.5 w-3.5 text-[#477A65]" />
            {exporting === "csv" ? "..." : "CSV"}
          </button>
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => void handleExport("xlsx")}
            className="inline-flex items-center gap-1 rounded-lg border border-[#477A65]/40 bg-white px-2.5 py-2 text-xs font-medium text-[#477A65] hover:bg-[#477A65]/5 disabled:opacity-50"
          >
            <FileSpreadsheet className="h-3.5 w-3.5" />
            {exporting === "xlsx" ? "..." : "Excel"}
          </button>
          <button
            type="button"
            disabled={exporting !== null}
            onClick={() => void handleExport("pdf")}
            className="inline-flex items-center gap-1 rounded-lg bg-[#477A65] px-2.5 py-2 text-xs font-medium text-white hover:bg-[#3b6755] disabled:opacity-50"
          >
            <FileText className="h-3.5 w-3.5" />
            {exporting === "pdf" ? "..." : "PDF"}
          </button>
        </div>
      </div>

      {exportError && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs text-red-700">
          {exportError}
        </div>
      )}
    </div>
  );
}

export function FormulaReferenceBox({ formulas }: { formulas?: Record<string, string> }) {
  if (!formulas || Object.keys(formulas).length === 0) return null;
  return (
    <div className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
      <div className="flex items-center gap-2 text-xs font-semibold text-[#252B28] uppercase">
        <Info className="h-4 w-4 text-[#477A65]" />
        Calculated Metric Formulas
      </div>
      <dl className="mt-2.5 grid gap-2 text-[11px] sm:grid-cols-2 lg:grid-cols-3">
        {Object.entries(formulas).map(([k, expr]) => (
          <div key={k} className="rounded-lg bg-[#F7F8F6] px-3 py-2">
            <dt className="font-mono font-semibold text-[#477A65]">{k}</dt>
            <dd className="mt-0.5 text-[#858D88]">{expr}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
