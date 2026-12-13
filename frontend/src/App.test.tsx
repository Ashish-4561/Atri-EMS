import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { apiClient, tokenStorage } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import type { RoleOut, UserOut } from "./types/auth";

const SUPER_ADMIN_USER: UserOut = {
  id: "u-1",
  email: "admin@acme.example",
  full_name: "Aarav Super Admin",
  is_active: true,
  last_login_at: "2026-12-08T10:00:00Z",
  created_at: "2026-12-08T10:00:00Z",
  organization_id: "org-1",
  organization: {
    id: "org-1",
    name: "Acme Retail Group",
    slug: "acme-retail-group",
    subscription_status: "active",
    is_active: true,
  },
  role: {
    id: "r-1",
    code: "super_admin",
    name: "Super Admin",
    description: "Full access",
    hierarchy_level: 100,
  },
};

const EMPLOYEE_USER: UserOut = {
  ...SUPER_ADMIN_USER,
  id: "u-2",
  email: "staff@acme.example",
  full_name: "Store Executive",
  role: {
    id: "r-5",
    code: "employee",
    name: "Employee",
    description: "Execute assigned tasks",
    hierarchy_level: 20,
  },
};

function renderWithRouter(initialRoute: string) {
  return render(
    <MemoryRouter initialEntries={[initialRoute]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("Atri EMS Landing, Registration, Auth & Role-Based Shell", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    tokenStorage.clear();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders Atri EMS public landing page at / and redirects protected routes to /login", async () => {
    renderWithRouter("/");
    expect(await screen.findByText("Atri EMS")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /create organization/i }).length).toBeGreaterThan(0);
    expect(screen.getAllByRole("link", { name: /sign in/i }).length).toBeGreaterThan(0);

    cleanup();
    renderWithRouter("/tasks");
    expect(await screen.findByRole("heading", { name: /atri ems/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("validates organization registration form and redirects new owner to dashboard", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "registerOrganization").mockResolvedValue({
      access_token: "acc-new",
      refresh_token: "ref-new",
      token_type: "bearer",
      expires_in: 1800,
      user: SUPER_ADMIN_USER,
    });
    vi.spyOn(apiClient, "getHealth").mockResolvedValue({
      status: "ok",
      app_name: "Atri EMS - Employee Management System",
      environment: "development",
      database: "connected",
      timestamp: "2026-12-08T12:00:00Z",
    });
    vi.spyOn(apiClient, "getUnreadNotificationCount").mockResolvedValue({ unread_count: 0 });

    renderWithRouter("/register");

    await user.type(screen.getByLabelText(/organization name/i), "Acme Retail Group");
    await user.type(screen.getByLabelText(/owner \/ administrator name/i), "Aarav Super Admin");
    await user.type(screen.getByLabelText(/business email/i), "admin@acme.example");
    await user.type(screen.getByLabelText(/phone number/i), "+91 9820011223");
    await user.type(screen.getByLabelText(/^password$/i), "StrongPass!123");
    await user.type(screen.getByLabelText(/confirm password/i), "Mismatch!123");
    await user.click(screen.getByRole("button", { name: /create organization & workspace/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /password and confirm password do not match/i
    );

    await user.clear(screen.getByLabelText(/confirm password/i));
    await user.type(screen.getByLabelText(/confirm password/i), "StrongPass!123");
    await user.click(screen.getByRole("button", { name: /create organization & workspace/i }));

    expect(await screen.findByText(/operations portal overview/i)).toBeInTheDocument();
    expect(screen.getAllByText(/acme retail group/i).length).toBeGreaterThan(0);
  });

  it("validates missing credentials and logs in successfully", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "login").mockResolvedValue({
      access_token: "acc-token",
      refresh_token: "ref-token",
      token_type: "bearer",
      expires_in: 1800,
      user: SUPER_ADMIN_USER,
    });
    vi.spyOn(apiClient, "getHealth").mockResolvedValue({
      status: "ok",
      app_name: "Atri EMS - Employee Management System",
      environment: "development",
      database: "connected",
      timestamp: "2026-12-08T12:00:00Z",
    });

    renderWithRouter("/login");

    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /please enter both email and password/i
    );

    await user.type(screen.getByLabelText(/email address/i), "admin@acme.example");
    await user.type(screen.getByLabelText(/password/i), "StrongPass!123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText(/operations portal overview/i)).toBeInTheDocument();
    expect(await screen.findByText(/api operational/i)).toBeInTheDocument();
    expect(await screen.findByText(/postgresql: connected/i)).toBeInTheDocument();
  });

  it("blocks employee role from accessing /roles route", async () => {
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);

    renderWithRouter("/roles");
    expect(await screen.findByText(/access restricted/i)).toBeInTheDocument();
  });

  it("allows super_admin to view roles table on /roles", async () => {
    const roles: RoleOut[] = [SUPER_ADMIN_USER.role, EMPLOYEE_USER.role];
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(SUPER_ADMIN_USER);
    vi.spyOn(apiClient, "listRoles").mockResolvedValue(roles);

    renderWithRouter("/roles");
    expect(await screen.findByText(/system roles & hierarchy/i)).toBeInTheDocument();
    expect(await screen.findByText("super_admin")).toBeInTheDocument();
    expect(await screen.findByText("employee")).toBeInTheDocument();
  });
});
