import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { apiClient, tokenStorage } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import type { UserOut } from "./types/auth";
import type { TaskOut } from "./types/tasks";

const EMPLOYEE_USER: UserOut = {
  id: "u-emp",
  email: "ananya@dhanrajjewellers.com",
  full_name: "Ananya Joshi",
  is_active: true,
  last_login_at: null,
  created_at: "2026-12-01T10:00:00Z",
  role: {
    id: "r-5",
    code: "employee",
    name: "Employee",
    description: "Employee",
    hierarchy_level: 20,
  },
};

const MANAGER_USER: UserOut = {
  ...EMPLOYEE_USER,
  id: "u-bm",
  email: "bm@dhanrajjewellers.com",
  full_name: "Branch Manager",
  role: {
    id: "r-3",
    code: "branch_manager",
    name: "Branch Manager",
    description: "Branch Manager",
    hierarchy_level: 60,
  },
};

const REJECTED_TASK: TaskOut = {
  id: "t-100",
  task_code: "TSK-40000001",
  title: "Bridal Necklace Tray Inventory",
  description: "Count all bridal necklace trays.",
  branch_id: "b-1",
  department_id: "d-1",
  assigned_employee_id: "e-1",
  session_id: null,
  recurrence_rule_id: null,
  occurrence_date: null,
  priority: "high",
  status: "rejected",
  progress_percent: 80,
  is_delegated: false,
  start_date: "2026-12-03",
  due_date: "2026-12-03",
  due_time: null,
  is_archived: false,
  started_at: "2026-12-03T06:00:00Z",
  submitted_at: "2026-12-03T07:00:00Z",
  verified_at: null,
  rejected_at: "2026-12-03T08:00:00Z",
  rejection_reason: "Missing tray #14 count.",
  completion_notes: "Initial count done",
  created_at: "2026-12-03T05:00:00Z",
  updated_at: "2026-12-03T08:00:00Z",
  branch: { id: "b-1", code: "MUM-HO", name: "Mumbai HO", is_active: true },
  department: { id: "d-1", code: "SALES", name: "Bridal Sales", is_active: true },
  assigned_employee: {
    id: "e-1",
    employee_code: "EMP-01",
    full_name: "Ananya Joshi",
    is_active: true,
  },
  session: null,
  assignments: [],
  progress_updates: [],
  submissions: [
    {
      id: "sub-1",
      task_id: "t-100",
      submission_number: 1,
      submitted_by_user_id: "u-emp",
      submitted_by_user: {
        id: "u-emp",
        full_name: "Ananya Joshi",
        email: "ananya@dhanrajjewellers.com",
      },
      submitted_by_employee_id: "e-1",
      submitted_by_employee: {
        id: "e-1",
        employee_code: "EMP-01",
        full_name: "Ananya Joshi",
        is_active: true,
      },
      submitted_at: "2026-12-03T07:00:00Z",
      submission_notes: "Submitted count",
      review_status: "rejected",
      reviewed_by_user_id: "u-bm",
      reviewed_by_user: {
        id: "u-bm",
        full_name: "Branch Manager",
        email: "bm@dhanrajjewellers.com",
      },
      reviewed_at: "2026-12-03T08:00:00Z",
      review_remarks: "Missing tray #14 count.",
    },
  ],
  activity_logs: [
    {
      id: "act-1",
      task_id: "t-100",
      activity_type: "task_rejected",
      description: "Submission rejected: Missing tray #14 count.",
      actor_user_id: "u-bm",
      actor_user: {
        id: "u-bm",
        full_name: "Branch Manager",
        email: "bm@dhanrajjewellers.com",
      },
      created_at: "2026-12-03T08:00:00Z",
    },
  ],
};

function renderAt(route: string) {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("Phase 4 Task Execution, Delegation & Dashboard UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("displays rejection remarks in employee workspace and allows resubmission + timeline view", async () => {
    const user = userEvent.setup();
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
    vi.spyOn(apiClient, "listEmployees").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "listTasks").mockResolvedValue({
      items: [REJECTED_TASK],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
    const submitSpy = vi.spyOn(apiClient, "submitTask").mockResolvedValue({
      ...REJECTED_TASK,
      status: "submitted_for_verification",
    });

    renderAt("/my-tasks");

    expect(await screen.findByText(/missing tray #14 count\./i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /open workspace/i }));

    expect(await screen.findByText(/resubmit for verification/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /activity timeline/i }));
    expect(
      await screen.findByText(/submission rejected: missing tray #14 count\./i)
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /execution & actions/i }));
    await user.click(screen.getByRole("button", { name: /resubmit task/i }));
    expect(submitSpy).toHaveBeenCalledWith("t-100", null);
  });

  it("allows manager to delegate a task from TasksPage execution modal", async () => {
    const user = userEvent.setup();
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(MANAGER_USER);
    vi.spyOn(apiClient, "listBranches").mockResolvedValue({
      items: [{ id: "b-1", code: "MUM-HO", name: "Mumbai HO", city: null, state: null, address: null, phone: null, email: null, is_active: true, created_at: "", updated_at: "" }],
      total: 1,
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
    vi.spyOn(apiClient, "listSessions").mockResolvedValue([]);
    vi.spyOn(apiClient, "listEmployees").mockResolvedValue({
      items: [
        {
          id: "e-2",
          employee_code: "EMP-02",
          full_name: "Dev Mehta",
          email: "dev@dhanrajjewellers.com",
          phone: null,
          branch_id: "b-1",
          department_id: "d-1",
          designation_id: "des-1",
          reporting_manager_id: null,
          user_id: null,
          date_of_joining: null,
          is_active: true,
          created_at: "",
          updated_at: "",
          branch: { id: "b-1", code: "MUM-HO", name: "Mumbai HO", is_active: true },
          department: { id: "d-1", code: "SALES", name: "Bridal Sales", is_active: true },
          designation: { id: "des-1", code: "EXEC", name: "Exec", is_active: true },
          reporting_manager: null,
          user: null,
        },
      ],
      total: 1,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "listTasks").mockResolvedValue({
      items: [REJECTED_TASK],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
    const delegateSpy = vi.spyOn(apiClient, "delegateTask").mockResolvedValue({
      ...REJECTED_TASK,
      is_delegated: true,
    });

    renderAt("/tasks");
    expect(await screen.findByText("Bridal Necklace Tray Inventory")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^view$/i }));

    await user.selectOptions(
      await screen.findByLabelText(/target employee for delegation/i),
      "e-2"
    );
    await user.type(
      screen.getByPlaceholderText(/reason for delegation/i),
      "Reassigned to evening shift"
    );
    await user.click(screen.getByRole("button", { name: /confirm delegation/i }));

    expect(delegateSpy).toHaveBeenCalledWith("t-100", {
      target_employee_id: "e-2",
      reason: "Reassigned to evening shift",
      assignment_type: "delegated",
    });
  });

  it("renders role-scoped execution dashboard on OverviewPage", async () => {
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
    vi.spyOn(apiClient, "getHealth").mockResolvedValue({
      status: "ok",
      app_name: "Dhanraj Jain Jewellers",
      environment: "development",
      database: "connected",
      timestamp: "2026-12-03T10:00:00Z",
    });
    vi.spyOn(apiClient, "getExecutionDashboard").mockResolvedValue({
      role_code: "employee",
      is_employee_view: true,
      counts: {
        total_active: 4,
        pending: 1,
        in_progress: 1,
        submitted_for_verification: 1,
        approved: 0,
        rejected: 1,
        overdue: 0,
        delegated: 0,
      },
      attention_tasks: [REJECTED_TASK],
      recently_updated_tasks: [REJECTED_TASK],
      recent_activities: [
        {
          id: "act-1",
          task_id: "t-100",
          task_code: "TSK-40000001",
          task_title: "Bridal Necklace Tray Inventory",
          activity_type: "task_rejected",
          description: "Submission rejected: Missing tray #14 count.",
          actor_name: "Branch Manager",
          created_at: "2026-12-03T08:00:00Z",
        },
      ],
    });

    renderAt("/");

    expect(await screen.findByText(/my assigned tasks/i)).toBeInTheDocument();
    expect(await screen.findByText(/tasks requiring your action/i)).toBeInTheDocument();
    expect(await screen.findByText(/submission rejected: missing tray #14 count\./i)).toBeInTheDocument();
  });
});
