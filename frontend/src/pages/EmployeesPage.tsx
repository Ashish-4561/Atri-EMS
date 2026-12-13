import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Eye, KeyRound, Pencil, Plus, UserCheck, Users } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { FilterBar } from "../components/ui/FilterBar";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { RoleCode, RoleOut } from "../types/auth";
import type {
  BranchOut,
  DepartmentOut,
  DesignationOut,
  EmployeeOut,
  EmployeePayload,
} from "../types/organization";

const EMPTY_FORM: EmployeePayload = {
  employee_code: "",
  full_name: "",
  email: "",
  phone: "",
  branch_id: "",
  department_id: "",
  designation_id: "",
  reporting_manager_id: "",
  date_of_joining: "",
  is_active: true,
};

export function EmployeesPage() {
  const { user, hasRole } = useAuth();
  const canManageEmployees = hasRole("super_admin", "admin", "branch_manager");
  const canCreateAccounts = hasRole("super_admin", "admin");

  const [items, setItems] = useState<EmployeeOut[]>([]);
  const [branches, setBranches] = useState<BranchOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentOut[]>([]);
  const [designations, setDesignations] = useState<DesignationOut[]>([]);
  const [managerOptions, setManagerOptions] = useState<EmployeeOut[]>([]);
  const [roles, setRoles] = useState<RoleOut[]>([]);

  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [search, setSearch] = useState("");
  const [branchFilter, setBranchFilter] = useState("");
  const [departmentFilter, setDepartmentFilter] = useState("");
  const [accountFilter, setAccountFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<EmployeeOut | null>(null);
  const [form, setForm] = useState<EmployeePayload>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [detailItem, setDetailItem] = useState<EmployeeOut | null>(null);

  const [accountTarget, setAccountTarget] = useState<EmployeeOut | null>(null);
  const [accountPassword, setAccountPassword] = useState("");
  const [accountRole, setAccountRole] = useState<RoleCode>("employee");
  const [accountError, setAccountError] = useState<string | null>(null);
  const [creatingAccount, setCreatingAccount] = useState(false);

  const loadLookups = useCallback(async () => {
    try {
      const [bRes, dRes, desRes, mgrRes] = await Promise.all([
        apiClient.listBranches({ page: 1, page_size: 100 }),
        apiClient.listDepartments({ page: 1, page_size: 100 }),
        apiClient.listDesignations({ page: 1, page_size: 100 }),
        apiClient.listEmployees({ page: 1, page_size: 100, is_active: true }),
      ]);
      setBranches(bRes.items);
      setDepartments(dRes.items);
      setDesignations(desRes.items);
      setManagerOptions(mgrRes.items);
      if (canCreateAccounts) {
        const rRes = await apiClient.listRoles();
        setRoles(rRes);
      }
    } catch {
      // Errors on main list load will surface cleanly.
    }
  }, [canCreateAccounts]);

  useEffect(() => {
    void loadLookups();
  }, [loadLookups]);

  const loadEmployees = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listEmployees({
        search: search || undefined,
        branch_id: branchFilter || undefined,
        department_id: departmentFilter || undefined,
        has_user_account: accountFilter === "" ? "" : accountFilter === "true",
        is_active: statusFilter === "" ? "" : statusFilter === "true",
        page,
        page_size: pageSize,
      });
      setItems(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load employees.");
    } finally {
      setLoading(false);
    }
  }, [search, branchFilter, departmentFilter, accountFilter, statusFilter, page]);

  useEffect(() => {
    void loadEmployees();
  }, [loadEmployees]);

  function openCreate() {
    setEditing(null);
    setForm({
      ...EMPTY_FORM,
      branch_id: branches[0]?.id ?? "",
      department_id: departments[0]?.id ?? "",
      designation_id: designations[0]?.id ?? "",
    });
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(emp: EmployeeOut) {
    setEditing(emp);
    setForm({
      employee_code: emp.employee_code,
      full_name: emp.full_name,
      email: emp.email,
      phone: emp.phone ?? "",
      branch_id: emp.branch_id,
      department_id: emp.department_id,
      designation_id: emp.designation_id,
      reporting_manager_id: emp.reporting_manager_id ?? "",
      date_of_joining: emp.date_of_joining ?? "",
      is_active: emp.is_active,
    });
    setFormError(null);
    setFormOpen(true);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);

    const payload: EmployeePayload = {
      employee_code: form.employee_code,
      full_name: form.full_name,
      email: form.email,
      phone: form.phone || null,
      branch_id: form.branch_id,
      department_id: form.department_id,
      designation_id: form.designation_id,
      reporting_manager_id: form.reporting_manager_id || null,
      date_of_joining: form.date_of_joining || null,
      is_active: form.is_active,
    };

    try {
      if (editing) {
        await apiClient.updateEmployee(editing.id, payload);
      } else {
        await apiClient.createEmployee(payload);
      }
      setFormOpen(false);
      await loadEmployees();
      await loadLookups();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to save employee.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleActive(emp: EmployeeOut) {
    try {
      await apiClient.updateEmployee(emp.id, { is_active: !emp.is_active });
      await loadEmployees();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update employee status.");
    }
  }

  function openCreateAccount(emp: EmployeeOut) {
    setAccountTarget(emp);
    setAccountPassword("");
    setAccountRole("employee");
    setAccountError(null);
  }

  async function handleCreateAccount(e: FormEvent) {
    e.preventDefault();
    if (!accountTarget) {
      return;
    }
    setAccountError(null);
    setCreatingAccount(true);
    try {
      await apiClient.createEmployeeAccount(accountTarget.id, {
        password: accountPassword,
        role_code: accountRole,
        branch_ids: accountRole === "branch_manager" ? [accountTarget.branch_id] : [],
      });
      setAccountTarget(null);
      await loadEmployees();
    } catch (err) {
      setAccountError(
        err instanceof ApiError ? err.message : "Failed to create login account."
      );
    } finally {
      setCreatingAccount(false);
    }
  }

  const assignableRoles = roles.filter((r) => {
    if (user?.role.code === "super_admin") {
      return true;
    }
    return r.code !== "super_admin" && r.code !== "admin";
  });

  return (
    <div className="space-y-5">
      <PageHeader
        icon={Users}
        title="Employee Management"
        subtitle="Manage branch staff profiles, reporting hierarchy, and linked login accounts."
        action={
          canManageEmployees && (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
            >
              <Plus className="h-4 w-4" />
              Add Employee
            </button>
          )
        }
      />

      <FilterBar
        search={search}
        onSearchChange={(val) => {
          setSearch(val);
          setPage(1);
        }}
        searchPlaceholder="Search by employee code, name, email, or phone..."
        statusFilter={statusFilter}
        onStatusFilterChange={(val) => {
          setStatusFilter(val);
          setPage(1);
        }}
        extraFilters={
          <>
            <select
              aria-label="Branch filter"
              value={branchFilter}
              onChange={(e) => {
                setBranchFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm text-[#252B28] focus:border-[#477A65] focus:outline-none"
            >
              <option value="">All Branches</option>
              {branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Department filter"
              value={departmentFilter}
              onChange={(e) => {
                setDepartmentFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm text-[#252B28] focus:border-[#477A65] focus:outline-none"
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Login account filter"
              value={accountFilter}
              onChange={(e) => {
                setAccountFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm text-[#252B28] focus:border-[#477A65] focus:outline-none"
            >
              <option value="">All Login States</option>
              <option value="true">Has Login Account</option>
              <option value="false">No Login Account</option>
            </select>
          </>
        }
      />

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        {loading ? (
          <div className="p-6 text-sm text-[#858D88]">Loading employees...</div>
        ) : items.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#858D88]">
            No employees match your current filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                <tr>
                  <th className="px-5 py-3">Code</th>
                  <th className="px-5 py-3">Employee</th>
                  <th className="px-5 py-3">Branch</th>
                  <th className="px-5 py-3">Department / Role</th>
                  <th className="px-5 py-3">Login Account</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8ECE9]">
                {items.map((emp) => (
                  <tr key={emp.id} className="hover:bg-[#F7F8F6]/50">
                    <td className="px-5 py-3.5">
                      <code className="rounded bg-[#F7F8F6] px-2 py-0.5 text-xs font-medium text-[#477A65]">
                        {emp.employee_code}
                      </code>
                    </td>
                    <td className="px-5 py-3.5">
                      <p className="font-medium text-[#252B28]">{emp.full_name}</p>
                      <p className="text-xs text-[#858D88]">{emp.email}</p>
                    </td>
                    <td className="px-5 py-3.5 text-[#252B28]">{emp.branch.name}</td>
                    <td className="px-5 py-3.5">
                      <p className="text-[#252B28]">{emp.designation.name}</p>
                      <p className="text-xs text-[#858D88]">{emp.department.name}</p>
                    </td>
                    <td className="px-5 py-3.5">
                      {emp.user ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-[#C5A45B]/15 px-2.5 py-0.5 text-xs font-medium text-[#252B28]">
                          <UserCheck className="h-3 w-3 text-[#C5A45B]" />
                          {emp.user.role.name}
                        </span>
                      ) : (
                        <span className="text-xs text-[#858D88]">Not provisioned</span>
                      )}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge active={emp.is_active} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex flex-wrap items-center justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setDetailItem(emp)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                        >
                          <Eye className="h-3.5 w-3.5 text-[#858D88]" />
                          View
                        </button>
                        {canManageEmployees && (
                          <button
                            type="button"
                            onClick={() => openEdit(emp)}
                            className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                          >
                            <Pencil className="h-3.5 w-3.5 text-[#858D88]" />
                            Edit
                          </button>
                        )}
                        {canCreateAccounts && !emp.user && (
                          <button
                            type="button"
                            onClick={() => openCreateAccount(emp)}
                            className="inline-flex items-center gap-1 rounded-lg border border-[#477A65]/30 bg-[#477A65]/10 px-2.5 py-1 text-xs font-medium text-[#477A65] hover:bg-[#477A65]/20"
                          >
                            <KeyRound className="h-3.5 w-3.5" />
                            Create Login
                          </button>
                        )}
                        {canManageEmployees && (
                          <button
                            type="button"
                            onClick={() => void handleToggleActive(emp)}
                            className="rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#858D88] hover:bg-[#F7F8F6] hover:text-[#252B28]"
                          >
                            {emp.is_active ? "Deactivate" : "Activate"}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Pagination
          page={page}
          pageSize={pageSize}
          total={total}
          totalPages={totalPages}
          onPageChange={setPage}
        />
      </div>

      {/* Create / Edit Employee Modal */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? "Edit Employee" : "Create Employee"}
        subtitle="Employee records stay separate from login credentials until an account is provisioned."
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                Employee Code *
              </label>
              <input
                type="text"
                required
                value={form.employee_code}
                onChange={(e) => setForm({ ...form, employee_code: e.target.value })}
                placeholder="EMP-001"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Full Name *</label>
              <input
                type="text"
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Email *</label>
              <input
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Phone</label>
              <input
                type="text"
                value={form.phone ?? ""}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Branch *</label>
              <select
                required
                value={form.branch_id}
                onChange={(e) => setForm({ ...form, branch_id: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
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
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Department *</label>
              <select
                required
                value={form.department_id}
                onChange={(e) => setForm({ ...form, department_id: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              >
                <option value="">Select department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                Designation *
              </label>
              <select
                required
                value={form.designation_id}
                onChange={(e) => setForm({ ...form, designation_id: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              >
                <option value="">Select designation</option>
                {designations.map((des) => (
                  <option key={des.id} value={des.id}>
                    {des.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                Reporting Manager
              </label>
              <select
                value={form.reporting_manager_id ?? ""}
                onChange={(e) => setForm({ ...form, reporting_manager_id: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              >
                <option value="">None</option>
                {managerOptions
                  .filter((m) => m.id !== editing?.id)
                  .map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.full_name} ({m.employee_code})
                    </option>
                  ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                Date of Joining
              </label>
              <input
                type="date"
                value={form.date_of_joining ?? ""}
                onChange={(e) => setForm({ ...form, date_of_joining: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm text-[#252B28]">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              className="h-4 w-4 accent-[#477A65]"
            />
            Employee is active
          </label>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setFormOpen(false)}
              className="rounded-lg border border-[#E8ECE9] px-4 py-2 text-sm font-medium text-[#252B28] hover:bg-[#F7F8F6]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {submitting ? "Saving..." : editing ? "Save Changes" : "Create Employee"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Detail Modal */}
      <Modal
        open={Boolean(detailItem)}
        onClose={() => setDetailItem(null)}
        title={detailItem?.full_name || "Employee Details"}
        subtitle={detailItem ? `Code: ${detailItem.employee_code}` : undefined}
      >
        {detailItem && (
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Status</dt>
              <dd><StatusBadge active={detailItem.is_active} /></dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Email</dt>
              <dd className="text-[#252B28]">{detailItem.email}</dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Phone</dt>
              <dd className="text-[#252B28]">{detailItem.phone || "—"}</dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Branch</dt>
              <dd className="text-[#252B28]">{detailItem.branch.name}</dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Department</dt>
              <dd className="text-[#252B28]">{detailItem.department.name}</dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Designation</dt>
              <dd className="text-[#252B28]">{detailItem.designation.name}</dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Reporting Manager</dt>
              <dd className="text-[#252B28]">
                {detailItem.reporting_manager
                  ? `${detailItem.reporting_manager.full_name} (${detailItem.reporting_manager.employee_code})`
                  : "—"}
              </dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Date of Joining</dt>
              <dd className="text-[#252B28]">{detailItem.date_of_joining || "—"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#858D88]">Linked Login Account</dt>
              <dd className="font-medium text-[#477A65]">
                {detailItem.user
                  ? `${detailItem.user.email} (${detailItem.user.role.name})`
                  : "Not provisioned"}
              </dd>
            </div>
          </dl>
        )}
      </Modal>

      {/* Create Login Account Modal */}
      <Modal
        open={Boolean(accountTarget)}
        onClose={() => setAccountTarget(null)}
        title="Provision Login Account"
        subtitle={
          accountTarget
            ? `Create portal access for ${accountTarget.full_name} (${accountTarget.email})`
            : undefined
        }
      >
        <form onSubmit={handleCreateAccount} className="space-y-4">
          {accountError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {accountError}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">
              Assign Role *
            </label>
            <select
              value={accountRole}
              onChange={(e) => setAccountRole(e.target.value as RoleCode)}
              className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
            >
              {assignableRoles.map((r) => (
                <option key={r.id} value={r.code}>
                  {r.name}
                </option>
              ))}
            </select>
            <p className="mt-1 text-xs text-[#858D88]">
              Employees default to standard Employee permissions unless elevated explicitly.
            </p>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">
              Initial Password *
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={accountPassword}
              onChange={(e) => setAccountPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setAccountTarget(null)}
              className="rounded-lg border border-[#E8ECE9] px-4 py-2 text-sm font-medium text-[#252B28] hover:bg-[#F7F8F6]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creatingAccount}
              className="rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {creatingAccount ? "Creating..." : "Create Login Account"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
