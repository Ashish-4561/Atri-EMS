import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { apiClient, tokenStorage } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import type { UserOut } from "./types/auth";
import type { ChecklistInstanceOut, TaskOut } from "./types/tasks";

const ADMIN_USER: UserOut = {
  id: "u-1",
  email: "admin@dhanrajjewellers.com",
  full_name: "Super Admin",
  is_active: true,
  last_login_at: null,
  created_at: "2026-12-01T10:00:00Z",
  role: {
    id: "r-1",
    code: "super_admin",
    name: "Super Admin",
    description: "Full access",
    hierarchy_level: 100,
  },
};

const EMPLOYEE_USER: UserOut = {
  ...ADMIN_USER,
  id: "u-2",
  email: "staff@dhanrajjewellers.com",
  full_name: "Riya Staff",
  role: {
    id: "r-5",
    code: "employee",
    name: "Employee",
    description: "Staff",
    hierarchy_level: 20,
  },
};

const SAMPLE_TASK: TaskOut = {
  id: "t-1",
  task_code: "TSK-10000001",
  title: "Morning Gold Display Verification",
  description: "Inspect counter trays and tags.",
  branch_id: "b-1",
  department_id: "d-1",
  assigned_employee_id: "e-1",
  session_id: "s-1",
  recurrence_rule_id: null,
  occurrence_date: null,
  priority: "high",
  status: "pending",
  progress_percent: 0,
  is_delegated: false,
  start_date: "2026-12-03",
  due_date: "2026-12-03",
  due_time: "14:00:00",
  is_archived: false,
  started_at: null,
  submitted_at: null,
  verified_at: null,
  rejected_at: null,
  rejection_reason: null,
  completion_notes: null,
  created_at: "2026-12-02T10:00:00Z",
  updated_at: "2026-12-02T10:00:00Z",
  branch: { id: "b-1", code: "MUM-HO", name: "Mumbai Flagship", is_active: true },
  department: { id: "d-1", code: "SALES", name: "Bridal Sales", is_active: true },
  assigned_employee: {
    id: "e-1",
    employee_code: "EMP-01",
    full_name: "Riya Staff",
    is_active: true,
  },
  session: {
    id: "s-1",
    code: "SESSION_11_15",
    name: "11 AM – 3 PM",
    start_time: "11:00:00",
    end_time: "15:00:00",
    is_active: true,
  },
  assignments: [],
  progress_updates: [],
  submissions: [],
  activity_logs: [],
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

describe("Phase 3 Tasks, Checklists & Sessions UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("switches between List, Kanban, and Calendar views on /tasks", async () => {
    const user = userEvent.setup();
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(ADMIN_USER);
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
    vi.spyOn(apiClient, "listSessions").mockResolvedValue([]);
    vi.spyOn(apiClient, "listTasks").mockResolvedValue({
      items: [SAMPLE_TASK],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });

    renderAt("/tasks");

    expect(await screen.findByText("Morning Gold Display Verification")).toBeInTheDocument();
    expect(screen.getByText("TSK-10000001")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /kanban board/i }));
    const verificationLabels = await screen.findAllByText("Submitted for Verification");
    expect(verificationLabels.length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("Morning Gold Display Verification")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /calendar view/i }));
    expect(await screen.findByRole("button", { name: /today/i })).toBeInTheDocument();
  });

  it("renders daily checklist progress and toggles an item", async () => {
    const user = userEvent.setup();
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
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
    vi.spyOn(apiClient, "listSessions").mockResolvedValue([]);
    vi.spyOn(apiClient, "listChecklistTemplates").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 50,
      total_pages: 1,
    });

    const instance: ChecklistInstanceOut = {
      id: "ci-1",
      template_id: "ct-1",
      branch_id: "b-1",
      department_id: "d-1",
      session_id: null,
      assigned_employee_id: "e-1",
      scheduled_date: "2026-12-03",
      status: "pending",
      created_at: "2026-12-03T06:00:00Z",
      updated_at: "2026-12-03T06:00:00Z",
      template: { id: "ct-1", code: "OPEN-CHK", title: "Showroom Opening", is_active: true },
      branch: { id: "b-1", code: "MUM-HO", name: "Mumbai Flagship", is_active: true },
      department: { id: "d-1", code: "SALES", name: "Bridal Sales", is_active: true },
      session: null,
      assigned_employee: null,
      total_items: 2,
      completed_items: 0,
      progress_percent: 0,
      items: [
        {
          id: "item-1",
          instance_id: "ci-1",
          template_item_id: "ti-1",
          title: "Verify vault seals",
          description: null,
          sort_order: 1,
          is_required: true,
          is_completed: false,
          completed_at: null,
          completed_by_user_id: null,
          notes: null,
        },
        {
          id: "item-2",
          instance_id: "ci-1",
          template_item_id: "ti-2",
          title: "Check gold rate display",
          description: null,
          sort_order: 2,
          is_required: true,
          is_completed: false,
          completed_at: null,
          completed_by_user_id: null,
          notes: null,
        },
      ],
    };

    vi.spyOn(apiClient, "listChecklistInstances").mockResolvedValue({
      items: [instance],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
    const toggleSpy = vi.spyOn(apiClient, "toggleChecklistItem").mockResolvedValue({
      ...instance,
      status: "in_progress",
      completed_items: 1,
      progress_percent: 50,
      items: [
        { ...instance.items[0], is_completed: true },
        instance.items[1],
      ],
    });

    renderAt("/checklists");

    expect(await screen.findByText("Showroom Opening")).toBeInTheDocument();
    expect(screen.getByText("0/2 items")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /open checklist/i }));
    const checkbox = await screen.findByLabelText(/verify vault seals/i);
    await user.click(checkbox);

    expect(toggleSpy).toHaveBeenCalledWith("ci-1", "item-1", true);
    expect(await screen.findByText(/1\/2 completed \(50%\)/i)).toBeInTheDocument();
  });

  it("blocks employees from /sessions configuration route", async () => {
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);

    renderAt("/sessions");
    expect(await screen.findByText(/access restricted/i)).toBeInTheDocument();
  });
});
