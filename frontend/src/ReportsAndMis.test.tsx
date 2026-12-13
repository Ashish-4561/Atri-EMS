import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { apiClient, tokenStorage } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import type { UserOut } from "./types/auth";
import type { MisOverviewReportOut, TaskPerformanceReportOut } from "./types/reports";

const MANAGER_USER: UserOut = {
  id: "u-bm",
  email: "bm@dhanrajjewellers.com",
  full_name: "Rohan Kulkarni",
  is_active: true,
  last_login_at: null,
  created_at: "2026-12-01T10:00:00Z",
  role: {
    id: "r-3",
    code: "branch_manager",
    name: "Branch Manager",
    description: "Branch Manager",
    hierarchy_level: 60,
  },
};

const EMPLOYEE_USER: UserOut = {
  ...MANAGER_USER,
  id: "u-emp",
  email: "ananya@dhanrajjewellers.com",
  full_name: "Ananya Joshi",
  role: {
    id: "r-5",
    code: "employee",
    name: "Employee",
    description: "Employee",
    hierarchy_level: 20,
  },
};

const SAMPLE_OVERVIEW: MisOverviewReportOut = {
  meta: {
    preset: "this_month",
    date_from: "2026-12-01",
    date_to: "2026-12-02",
    branch_id: null,
    branch_name: null,
    department_id: null,
    department_name: null,
    generated_at: "2026-12-02T12:00:00Z",
  },
  total_branches: 2,
  total_active_employees: 12,
  total_tasks: 28,
  pending_tasks: 5,
  in_progress_tasks: 6,
  submitted_tasks: 4,
  approved_tasks: 11,
  rejected_tasks: 1,
  overdue_tasks: 2,
  delegated_tasks: 3,
  checklist_completion_rate: 84.5,
  active_fms_flows: 4,
  completed_fms_flows: 9,
  overdue_fms_stages: 1,
  task_status_distribution: [
    { key: "approved", label: "Approved", count: 11 },
    { key: "in_progress", label: "In Progress", count: 6 },
  ],
  daily_completion_trend: [{ date: "2026-12-02", created_count: 8, completed_count: 6 }],
  fms_status_distribution: [{ key: "in_progress", label: "In Progress", count: 4 }],
  checklist_completion_trend: [
    { date: "2026-12-02", total_items: 20, completed_items: 17, completion_rate: 85.0 },
  ],
  branch_comparison: [
    { branch_name: "Mumbai HO", assigned_tasks: 18, completed_tasks: 9, overdue_tasks: 1 },
  ],
  department_comparison: [],
  formulas: {
    task_completion_percentage: "ROUND((approved_tasks / total_tasks_in_scope) * 100, 1)",
  },
};

const SAMPLE_TASK_REPORT: TaskPerformanceReportOut = {
  meta: SAMPLE_OVERVIEW.meta,
  summary: {
    tasks_created: 28,
    tasks_assigned: 27,
    tasks_completed: 15,
    tasks_approved: 11,
    tasks_rejected: 1,
    tasks_pending: 5,
    tasks_in_progress: 6,
    tasks_submitted: 4,
    tasks_overdue: 2,
    completion_percentage: 39.3,
    avg_completion_hours: 4.5,
    avg_verification_hours: 1.2,
    repeatedly_rejected_tasks: 1,
    delegated_tasks: 3,
  },
  status_distribution: SAMPLE_OVERVIEW.task_status_distribution,
  daily_completion_trend: SAMPLE_OVERVIEW.daily_completion_trend,
  items: [
    {
      task_id: "t-1",
      task_code: "TSK-6001",
      title: "Vault Diamond Tray Count",
      branch_name: "Mumbai HO",
      department_name: "Vault",
      assigned_employee_name: "Ananya Joshi",
      priority: "high",
      status: "approved",
      due_date: "2026-12-02",
      is_delegated: false,
      is_overdue: false,
      rejection_count: 0,
      completion_hours: 3.2,
      verification_hours: 0.8,
    },
  ],
  total: 1,
  page: 1,
  page_size: 15,
  total_pages: 1,
  formulas: SAMPLE_OVERVIEW.formulas,
};

describe("Phase 6 Reports & MIS UI", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    tokenStorage.setTokens("access", "refresh");
    vi.spyOn(apiClient, "listBranches").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "listDepartments").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "listEmployees").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
  });

  it("renders MIS Overview KPIs, switches to Task Reports, and triggers CSV export", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(MANAGER_USER);
    const overviewSpy = vi
      .spyOn(apiClient, "getMisOverviewReport")
      .mockResolvedValue(SAMPLE_OVERVIEW);
    vi.spyOn(apiClient, "getTaskReport").mockResolvedValue(SAMPLE_TASK_REPORT);

    // Mock URL create/revoke for export trigger in jsdom
    const createUrlSpy = vi.fn().mockReturnValue("blob:test");
    const revokeUrlSpy = vi.fn();
    Object.defineProperty(globalThis.URL, "createObjectURL", { value: createUrlSpy, configurable: true });
    Object.defineProperty(globalThis.URL, "revokeObjectURL", { value: revokeUrlSpy, configurable: true });
    const exportSpy = vi
      .spyOn(apiClient, "exportReportBlob")
      .mockResolvedValue(new Blob(["csv-data"], { type: "text/csv" }));

    render(
      <MemoryRouter initialEntries={["/reports"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("84.5%")).toBeInTheDocument();
    expect(screen.getByText("Task Status Distribution")).toBeInTheDocument();
    expect(overviewSpy).toHaveBeenCalled();

    // Switch date preset filter
    await user.selectOptions(screen.getByLabelText("Date preset filter"), "today");
    expect(overviewSpy).toHaveBeenCalledWith(
      expect.objectContaining({ preset: "today" })
    );

    // Switch to Task Reports tab and verify row + export trigger
    await user.click(screen.getByRole("button", { name: "Task Reports" }));
    expect(await screen.findByText("Vault Diamond Tray Count")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /CSV/i }));
    expect(exportSpy).toHaveBeenCalledWith(
      "tasks",
      "csv",
      expect.objectContaining({ preset: "today" })
    );
  });

  it("hides restricted management tabs from Employee role in Reports & MIS", async () => {
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
    vi.spyOn(apiClient, "getMisOverviewReport").mockResolvedValue(SAMPLE_OVERVIEW);

    render(
      <MemoryRouter initialEntries={["/reports"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByRole("button", { name: "Task Reports" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Checklist Reports" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Branch Reports" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Verification Reports" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "FMS Reports" })).not.toBeInTheDocument();
  });
});
