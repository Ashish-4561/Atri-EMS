import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { apiClient, tokenStorage } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import type { UserOut } from "./types/auth";
import type { BranchOut, EmployeeOut, PaginatedResponse, UserManageOut } from "./types/organization";

const SUPER_ADMIN_USER: UserOut = {
  id: "u-1",
  email: "admin@dhanrajjewellers.com",
  full_name: "Dhanraj Super Admin",
  is_active: true,
  last_login_at: "2026-12-02T10:00:00Z",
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
  ...SUPER_ADMIN_USER,
  id: "u-2",
  email: "staff@dhanrajjewellers.com",
  full_name: "Store Staff",
  role: {
    id: "r-5",
    code: "employee",
    name: "Employee",
    description: "Standard staff",
    hierarchy_level: 20,
  },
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

describe("Phase 2 Organization Structure UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders branches table and opens create modal", async () => {
    const user = userEvent.setup();
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(SUPER_ADMIN_USER);

    const branch: BranchOut = {
      id: "b-1",
      code: "DJJ-HO",
      name: "Mumbai Head Office",
      city: "Mumbai",
      state: "Maharashtra",
      address: "Zaveri Bazaar",
      phone: "022-12345678",
      email: "ho@dhanrajjewellers.com",
      is_active: true,
      created_at: "2026-12-02T10:00:00Z",
      updated_at: "2026-12-02T10:00:00Z",
    };

    const pageResp: PaginatedResponse<BranchOut> = {
      items: [branch],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    };

    vi.spyOn(apiClient, "listBranches").mockResolvedValue(pageResp);

    renderAt("/branches");

    expect(await screen.findByText("Mumbai Head Office")).toBeInTheDocument();
    expect(screen.getByText("DJJ-HO")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /add branch/i }));
    expect(await screen.findByRole("dialog", { name: /create branch/i })).toBeInTheDocument();
  });

  it("allows provisioning login account for unlinked employee with employee role default", async () => {
    const user = userEvent.setup();
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(SUPER_ADMIN_USER);

    const emp: EmployeeOut = {
      id: "e-1",
      employee_code: "EMP-001",
      full_name: "Neha Joshi",
      email: "neha@dhanrajjewellers.com",
      phone: "9876543210",
      branch_id: "b-1",
      department_id: "d-1",
      designation_id: "des-1",
      reporting_manager_id: null,
      user_id: null,
      date_of_joining: null,
      is_active: true,
      created_at: "2026-12-02T10:00:00Z",
      updated_at: "2026-12-02T10:00:00Z",
      branch: { id: "b-1", code: "DJJ-HO", name: "Mumbai HO", is_active: true },
      department: { id: "d-1", code: "SALES", name: "Bridal Sales", is_active: true },
      designation: { id: "des-1", code: "EXEC", name: "Sales Executive", is_active: true },
      reporting_manager: null,
      user: null,
    };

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
    vi.spyOn(apiClient, "listDesignations").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "listRoles").mockResolvedValue([
      SUPER_ADMIN_USER.role,
      EMPLOYEE_USER.role,
    ]);
    vi.spyOn(apiClient, "listEmployees").mockResolvedValue({
      items: [emp],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });
    const provisionSpy = vi.spyOn(apiClient, "createEmployeeAccount").mockResolvedValue({
      ...emp,
      user_id: "u-99",
      user: {
        id: "u-99",
        email: emp.email,
        full_name: emp.full_name,
        is_active: true,
        role: EMPLOYEE_USER.role,
      },
    });

    renderAt("/employees");

    expect(await screen.findByText("Neha Joshi")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /create login/i }));

    expect(
      await screen.findByRole("dialog", { name: /provision login account/i })
    ).toBeInTheDocument();
    await user.type(screen.getByPlaceholderText(/minimum 8 characters/i), "StrongPass!123");
    await user.click(screen.getByRole("button", { name: /create login account/i }));

    expect(provisionSpy).toHaveBeenCalledWith("e-1", {
      password: "StrongPass!123",
      role_code: "employee",
      branch_ids: [],
    });
  });

  it("blocks employees from /users and allows super_admin to view user management", async () => {
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);

    renderAt("/users");
    expect(await screen.findByText(/access restricted/i)).toBeInTheDocument();

    vi.restoreAllMocks();
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(SUPER_ADMIN_USER);
    vi.spyOn(apiClient, "listRoles").mockResolvedValue([SUPER_ADMIN_USER.role]);
    vi.spyOn(apiClient, "listBranches").mockResolvedValue({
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
    const userRow: UserManageOut = {
      id: "u-1",
      email: "admin@dhanrajjewellers.com",
      full_name: "Dhanraj Super Admin",
      is_active: true,
      last_login_at: null,
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
      role: SUPER_ADMIN_USER.role,
      employee: null,
      assigned_branches: [],
    };
    vi.spyOn(apiClient, "listUsers").mockResolvedValue({
      items: [userRow],
      total: 1,
      page: 1,
      page_size: 10,
      total_pages: 1,
    });

    renderAt("/users");
    expect(await screen.findByText(/user management & role assignment/i)).toBeInTheDocument();
    expect(await screen.findByText("admin@dhanrajjewellers.com")).toBeInTheDocument();
  });
});
