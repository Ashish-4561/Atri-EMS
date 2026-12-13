import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { apiClient, tokenStorage } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import type { UserOut } from "./types/auth";
import type {
  AuditLogOut,
  TaskAttachmentOut,
  TaskOut,
  VerificationHistoryItemOut,
  VerificationQueueItemOut,
} from "./types/tasks";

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
  full_name: "Rohan Kulkarni",
  role: {
    id: "r-3",
    code: "branch_manager",
    name: "Branch Manager",
    description: "Branch Manager",
    hierarchy_level: 60,
  },
};

const SAMPLE_ATTACHMENT: TaskAttachmentOut = {
  id: "att-1",
  task_id: "t-201",
  submission_id: "sub-201",
  original_filename: "vault_seal_photo.png",
  content_type: "image/png",
  file_size_bytes: 20480,
  uploaded_by_user_id: "u-emp",
  uploaded_by_user: {
    id: "u-emp",
    full_name: "Ananya Joshi",
    email: "ananya@dhanrajjewellers.com",
  },
  created_at: "2026-12-03T10:05:00Z",
  download_url: "/api/v1/attachments/att-1/download",
};

const SUBMITTED_TASK: TaskOut = {
  id: "t-201",
  task_code: "TSK-50000001",
  title: "Night Locker Verification Proof",
  description: "Verify both inner and outer seals with photo evidence.",
  branch_id: "b-1",
  department_id: "d-1",
  assigned_employee_id: "e-1",
  session_id: null,
  recurrence_rule_id: null,
  occurrence_date: null,
  priority: "critical",
  status: "submitted_for_verification",
  progress_percent: 100,
  is_delegated: false,
  start_date: "2026-12-03",
  due_date: "2026-12-03",
  due_time: null,
  is_archived: false,
  started_at: "2026-12-03T09:00:00Z",
  submitted_at: "2026-12-03T10:10:00Z",
  verified_at: null,
  rejected_at: null,
  rejection_reason: null,
  completion_notes: "All seals intact and photo uploaded.",
  created_at: "2026-12-03T08:00:00Z",
  updated_at: "2026-12-03T10:10:00Z",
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
  progress_updates: [
    {
      id: "pu-1",
      task_id: "t-201",
      progress_percent: 100,
      notes: "Sealed safe #2 and captured seal photo.",
      created_by_user_id: "u-emp",
      created_by_user: {
        id: "u-emp",
        full_name: "Ananya Joshi",
        email: "ananya@dhanrajjewellers.com",
      },
      created_at: "2026-12-03T10:08:00Z",
    },
  ],
  submissions: [
    {
      id: "sub-201",
      task_id: "t-201",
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
      submitted_at: "2026-12-03T10:10:00Z",
      submission_notes: "All seals intact and photo uploaded.",
      review_status: "pending_review",
      reviewed_by_user_id: null,
      reviewed_by_user: null,
      reviewed_at: null,
      review_remarks: null,
      attachments: [SAMPLE_ATTACHMENT],
    },
  ],
  activity_logs: [],
  attachments: [SAMPLE_ATTACHMENT],
};

const QUEUE_ITEM: VerificationQueueItemOut = {
  task_id: "t-201",
  task_code: "TSK-50000001",
  title: "Night Locker Verification Proof",
  priority: "critical",
  status: "submitted_for_verification",
  due_date: "2026-12-03",
  submitted_at: "2026-12-03T10:10:00Z",
  submission_number: 1,
  attachment_count: 1,
  branch: SUBMITTED_TASK.branch,
  department: SUBMITTED_TASK.department,
  assigned_employee: SUBMITTED_TASK.assigned_employee,
};

const HISTORY_ITEM: VerificationHistoryItemOut = {
  submission_id: "sub-201",
  task_id: "t-201",
  task_code: "TSK-50000001",
  task_title: "Night Locker Verification Proof",
  task_status: "approved",
  task_is_archived: true,
  submission_number: 1,
  submitted_at: "2026-12-03T10:10:00Z",
  submission_notes: "All seals intact and photo uploaded.",
  review_status: "approved",
  reviewed_at: "2026-12-03T10:30:00Z",
  review_remarks: "Verified crisp image.",
  branch: SUBMITTED_TASK.branch,
  department: SUBMITTED_TASK.department,
  assigned_employee: SUBMITTED_TASK.assigned_employee,
  submitted_by_user: SUBMITTED_TASK.submissions[0].submitted_by_user,
  reviewed_by_user: {
    id: "u-bm",
    full_name: "Rohan Kulkarni",
    email: "bm@dhanrajjewellers.com",
  },
  attachments: [SAMPLE_ATTACHMENT],
};

const AUDIT_ENTRY: AuditLogOut = {
  id: "aud-1",
  event_type: "task.approved",
  entity_type: "task",
  entity_id: "t-201",
  actor_user_id: "u-bm",
  actor_email: "bm@dhanrajjewellers.com",
  actor_name: "Rohan Kulkarni",
  branch_id: "b-1",
  department_id: "d-1",
  branch: SUBMITTED_TASK.branch,
  department: SUBMITTED_TASK.department,
  description: "Approved task TSK-50000001.",
  changes_json: {
    before: { status: "submitted_for_verification" },
    after: { status: "approved", remarks: "Verified crisp image." },
  },
  created_at: "2026-12-03T10:30:00Z",
};

function mockDropdownApis() {
  vi.spyOn(apiClient, "listBranches").mockResolvedValue({
    items: [SUBMITTED_TASK.branch as never],
    total: 1,
    page: 1,
    page_size: 100,
    total_pages: 1,
  });
  vi.spyOn(apiClient, "listDepartments").mockResolvedValue({
    items: [SUBMITTED_TASK.department as never],
    total: 1,
    page: 1,
    page_size: 100,
    total_pages: 1,
  });
  vi.spyOn(apiClient, "listEmployees").mockResolvedValue({
    items: [SUBMITTED_TASK.assigned_employee as never],
    total: 1,
    page: 1,
    page_size: 100,
    total_pages: 1,
  });
}

describe("Phase 5 Verification and Audit Management UI", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    tokenStorage.setTokens("access-token", "refresh-token");
  });

  it("allows manager to review evidence and approve a submitted task from Verification Queue", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(MANAGER_USER);
    mockDropdownApis();
    vi.spyOn(apiClient, "listVerificationQueue").mockResolvedValue({
      items: [QUEUE_ITEM],
      total: 1,
      page: 1,
      page_size: 15,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "getTask").mockResolvedValue(SUBMITTED_TASK);
    const approveSpy = vi.spyOn(apiClient, "approveTask").mockResolvedValue({
      ...SUBMITTED_TASK,
      status: "approved",
    });

    render(
      <MemoryRouter initialEntries={["/verifications"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Night Locker Verification Proof")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Review/i }));

    expect(await screen.findByText("vault_seal_photo.png")).toBeInTheDocument();
    expect(screen.getByText("Sealed safe #2 and captured seal photo.")).toBeInTheDocument();

    await user.type(
      screen.getByPlaceholderText(/Optional verification remarks/i),
      "Seal photo verified clearly."
    );
    await user.click(screen.getByRole("button", { name: /Approve Submission/i }));

    expect(approveSpy).toHaveBeenCalledWith("t-201", "Seal photo verified clearly.");
    expect(await screen.findByText(/Approved TSK-50000001/i)).toBeInTheDocument();
  });

  it("renders Verification History including archived task indicator and evidence drawer", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
    vi.spyOn(apiClient, "listVerificationHistory").mockResolvedValue({
      items: [HISTORY_ITEM],
      total: 1,
      page: 1,
      page_size: 15,
      total_pages: 1,
    });

    render(
      <MemoryRouter initialEntries={["/verification-history"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Night Locker Verification Proof")).toBeInTheDocument();
    expect(screen.getByText("Archived")).toBeInTheDocument();
    expect(screen.getByText("Verified crisp image.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /1 file/i }));
    expect(await screen.findByText("vault_seal_photo.png")).toBeInTheDocument();
  });

  it("enforces manager-only Audit Logs viewer and inspects sanitized diffs", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(MANAGER_USER);
    mockDropdownApis();
    vi.spyOn(apiClient, "listAuditLogs").mockResolvedValue({
      items: [AUDIT_ENTRY],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });

    render(
      <MemoryRouter initialEntries={["/audit-logs"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("task.approved")).toBeInTheDocument();
    expect(screen.getByText("Approved task TSK-50000001.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Inspect/i }));
    expect(await screen.findByText("Sanitized Change Payload")).toBeInTheDocument();
    expect(screen.getByText(/submitted_for_verification/i)).toBeInTheDocument();
  });

  it("blocks employee from Audit Logs route and hides Recent Audit Trail on Overview", async () => {
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
    const auditSpy = vi.spyOn(apiClient, "listAuditLogs");
    vi.spyOn(apiClient, "getHealth").mockResolvedValue({
      status: "ok",
      app_name: "Dhanraj Jain Jewellers Retail Operations API",
      environment: "development",
      database: "connected",
      timestamp: "2026-12-03T10:00:00Z",
    });
    vi.spyOn(apiClient, "getExecutionDashboard").mockResolvedValue({
      role_code: "employee",
      is_employee_view: true,
      counts: {
        total_active: 1,
        pending: 0,
        in_progress: 0,
        submitted_for_verification: 0,
        approved: 1,
        rejected: 0,
        overdue: 0,
        delegated: 0,
      },
      attention_tasks: [],
      recently_updated_tasks: [],
      recent_activities: [],
      recent_verifications: [HISTORY_ITEM],
      recent_audit_logs: [],
    });

    render(
      <MemoryRouter initialEntries={["/audit-logs"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Access Restricted")).toBeInTheDocument();
    expect(auditSpy).not.toHaveBeenCalled();

    render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Recent Verification Decisions")).toBeInTheDocument();
    expect(screen.queryByText("Recent Audit Trail")).not.toBeInTheDocument();
  });
});
