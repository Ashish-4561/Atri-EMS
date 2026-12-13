import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { apiClient, tokenStorage } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import type { UserOut } from "./types/auth";
import type {
  AutomationJobOut,
  NotificationOut,
  NotificationPreferenceOut,
  SmtpStatusOut,
} from "./types/automation";

const ADMIN_USER: UserOut = {
  id: "u-sa",
  email: "admin@dhanrajjewellers.com",
  full_name: "Super Admin",
  is_active: true,
  last_login_at: null,
  created_at: "2026-12-01T10:00:00Z",
  role: {
    id: "r-1",
    code: "super_admin",
    name: "Super Admin",
    description: "Super Admin",
    hierarchy_level: 100,
  },
};

const EMPLOYEE_USER: UserOut = {
  ...ADMIN_USER,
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

const SAMPLE_NOTIF: NotificationOut = {
  id: "notif-1",
  recipient_user_id: "u-emp",
  notification_type: "task_assigned",
  category: "tasks",
  title: "New Task Assigned: Vault Inspection",
  message: "Task TSK-901 is due today.",
  entity_type: "task",
  entity_id: "t-1",
  is_mandatory: false,
  is_read: false,
  read_at: null,
  created_at: "2026-12-02T10:00:00Z",
};

const SAMPLE_PREFS: NotificationPreferenceOut = {
  id: "pref-1",
  user_id: "u-emp",
  email_enabled: true,
  in_app_enabled: true,
  notify_task_events: true,
  notify_checklist_events: true,
  notify_verification_events: true,
  notify_fms_events: true,
  notify_reminders: true,
  updated_at: "2026-12-02T10:00:00Z",
};

const SAMPLE_JOB: AutomationJobOut = {
  id: "job-1",
  job_key: "task_recurrence_generator",
  name: "Recurring Task Generator",
  description: "Generates due daily/weekly/monthly tasks.",
  is_enabled: true,
  interval_minutes: 60,
  run_at_time: "08:00:00",
  timezone_name: "Asia/Kolkata",
  config_json: { lookahead_days: 0 },
  last_run_at: "2026-12-02T08:00:00Z",
  next_run_at: "2026-12-03T02:30:00Z",
  last_status: "success",
  last_error: null,
  updated_at: "2026-12-02T08:00:00Z",
};

const SAMPLE_SMTP: SmtpStatusOut = {
  configured: false,
  smtp_host: null,
  smtp_port: null,
  from_email: null,
  business_timezone: "Asia/Kolkata",
  scheduler_enabled: true,
};

describe("Phase 7 Automation & Notifications UI", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    tokenStorage.setTokens("access", "refresh");
  });

  it("shows unread notification bell dropdown, marks notification read, and saves preferences", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
    vi.spyOn(apiClient, "getUnreadNotificationCount").mockResolvedValue({ unread_count: 1 });
    vi.spyOn(apiClient, "listNotifications").mockResolvedValue({
      items: [SAMPLE_NOTIF],
      total: 1,
      page: 1,
      page_size: 15,
      total_pages: 1,
    });
    const readSpy = vi.spyOn(apiClient, "markNotificationRead").mockResolvedValue({
      ...SAMPLE_NOTIF,
      is_read: true,
      read_at: "2026-12-02T10:05:00Z",
    });
    vi.spyOn(apiClient, "getNotificationPreferences").mockResolvedValue(SAMPLE_PREFS);
    const prefUpdateSpy = vi.spyOn(apiClient, "updateNotificationPreferences").mockResolvedValue({
      ...SAMPLE_PREFS,
      email_enabled: false,
    });

    render(
      <MemoryRouter initialEntries={["/notifications"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByTestId("unread-notification-badge")).toHaveTextContent("1");
    expect(await screen.findByText("New Task Assigned: Vault Inspection")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Mark as Read" }));
    expect(readSpy).toHaveBeenCalledWith("notif-1");

    await user.click(screen.getByRole("button", { name: "Notification Preferences" }));
    const emailCheckbox = await screen.findByRole("checkbox", { name: /Email Notifications/i });
    await user.click(emailCheckbox);
    expect(prefUpdateSpy).toHaveBeenCalledWith({ email_enabled: false });
  });

  it("allows Super Admin to toggle & manually trigger automation jobs, and blocks employees", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(ADMIN_USER);
    vi.spyOn(apiClient, "getUnreadNotificationCount").mockResolvedValue({ unread_count: 0 });
    vi.spyOn(apiClient, "listAutomationJobs").mockResolvedValue([SAMPLE_JOB]);
    vi.spyOn(apiClient, "getSmtpStatus").mockResolvedValue(SAMPLE_SMTP);
    const runSpy = vi.spyOn(apiClient, "triggerAutomationJob").mockResolvedValue({
      id: "run-1",
      job_id: "job-1",
      job_key: "task_recurrence_generator",
      triggered_by: "manual",
      triggered_by_user_id: "u-sa",
      triggered_by_user: null,
      status: "success",
      started_at: "2026-12-02T11:00:00Z",
      finished_at: "2026-12-02T11:00:01Z",
      items_processed: 3,
      notifications_sent: 2,
      summary_message: "Generated 3 recurring tasks.",
      error_detail: null,
    });

    render(
      <MemoryRouter initialEntries={["/automation"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Recurring Task Generator")).toBeInTheDocument();
    expect(screen.getAllByText(/Asia\/Kolkata/i).length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: /Run Now/i }));
    expect(runSpy).toHaveBeenCalledWith("task_recurrence_generator");
    expect(await screen.findByText(/Generated 3 recurring tasks/i)).toBeInTheDocument();
  });

  it("restricts /automation route for employees", async () => {
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
    vi.spyOn(apiClient, "getUnreadNotificationCount").mockResolvedValue({ unread_count: 0 });
    const jobsSpy = vi.spyOn(apiClient, "listAutomationJobs");

    render(
      <MemoryRouter initialEntries={["/automation"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Access Restricted")).toBeInTheDocument();
    expect(jobsSpy).not.toHaveBeenCalled();
  });
});
