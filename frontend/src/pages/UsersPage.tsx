import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Eye, KeyRound, Pencil, Plus, UserCog } from "lucide-react";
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
  EmployeeOut,
  UserManageOut,
} from "../types/organization";

export function UsersPage() {
  const { user: currentUser } = useAuth();

  const [items, setItems] = useState<UserManageOut[]>([]);
  const [roles, setRoles] = useState<RoleOut[]>([]);
  const [branches, setBranches] = useState<BranchOut[]>([]);
  const [unlinkedEmployees, setUnlinkedEmployees] = useState<EmployeeOut[]>([]);

  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState<RoleCode | "">("");
  const [branchFilter, setBranchFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<UserManageOut | null>(null);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [roleCode, setRoleCode] = useState<RoleCode>("employee");
  const [employeeId, setEmployeeId] = useState("");
  const [branchIds, setBranchIds] = useState<string[]>([]);
  const [isActive, setIsActive] = useState(true);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [detailItem, setDetailItem] = useState<UserManageOut | null>(null);
  const [resetTarget, setResetTarget] = useState<UserManageOut | null>(null);
  const [resetPassword, setResetPassword] = useState("");
  const [resetError, setResetError] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);

  const loadLookups = useCallback(async () => {
    try {
      const [rRes, bRes, eRes] = await Promise.all([
        apiClient.listRoles(),
        apiClient.listBranches({ page: 1, page_size: 100 }),
        apiClient.listEmployees({ page: 1, page_size: 100, has_user_account: false }),
      ]);
      setRoles(rRes);
      setBranches(bRes.items);
      setUnlinkedEmployees(eRes.items);
    } catch {
      // Main list error handler handles connectivity issues.
    }
  }, []);

  useEffect(() => {
    void loadLookups();
  }, [loadLookups]);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listUsers({
        search: search || undefined,
        role_code: roleFilter || undefined,
        branch_id: branchFilter || undefined,
        is_active: statusFilter === "" ? "" : statusFilter === "true",
        page,
        page_size: pageSize,
      });
      setItems(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load users.");
    } finally {
      setLoading(false);
    }
  }, [search, roleFilter, branchFilter, statusFilter, page]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  function openCreate() {
    setEditing(null);
    setEmail("");
    setFullName("");
    setPassword("");
    setRoleCode("employee");
    setEmployeeId("");
    setBranchIds([]);
    setIsActive(true);
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(target: UserManageOut) {
    setEditing(target);
    setEmail(target.email);
    setFullName(target.full_name);
    setPassword("");
    setRoleCode(target.role.code);
    setEmployeeId(target.employee?.id ?? "");
    setBranchIds(target.assigned_branches.map((b) => b.id));
    setIsActive(target.is_active);
    setFormError(null);
    setFormOpen(true);
  }

  function toggleBranchScope(branchId: string) {
    setBranchIds((prev) =>
      prev.includes(branchId) ? prev.filter((id) => id !== branchId) : [...prev, branchId]
    );
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);

    try {
      if (editing) {
        const hadEmployee = Boolean(editing.employee);
        await apiClient.updateUser(editing.id, {
          full_name: fullName,
          role_code: roleCode,
          is_active: isActive,
          employee_id: employeeId || null,
          unlink_employee: hadEmployee && !employeeId,
          branch_ids: branchIds,
        });
      } else {
        await apiClient.createUser({
          email,
          full_name: fullName,
          password,
          role_code: roleCode,
          is_active: isActive,
          employee_id: employeeId || null,
          branch_ids: branchIds,
        });
      }
      setFormOpen(false);
      await loadUsers();
      await loadLookups();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to save user.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleResetPassword(e: FormEvent) {
    e.preventDefault();
    if (!resetTarget) {
      return;
    }
    setResetError(null);
    setResetting(true);
    try {
      await apiClient.resetUserPassword(resetTarget.id, resetPassword);
      setResetTarget(null);
      setResetPassword("");
    } catch (err) {
      setResetError(err instanceof ApiError ? err.message : "Failed to reset password.");
    } finally {
      setResetting(false);
    }
  }

  const assignableRoles = roles.filter((r) => {
    if (currentUser?.role.code === "super_admin") {
      return true;
    }
    return r.code !== "super_admin" && r.code !== "admin";
  });

  return (
    <div className="space-y-5">
      <PageHeader
        icon={UserCog}
        title="User Management & Role Assignment"
        subtitle="Manage portal login accounts, role assignments, employee links, and branch scopes."
        action={
          <button
            type="button"
            onClick={openCreate}
            className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
          >
            <Plus className="h-4 w-4" />
            Create User
          </button>
        }
      />

      <FilterBar
        search={search}
        onSearchChange={(val) => {
          setSearch(val);
          setPage(1);
        }}
        searchPlaceholder="Search by name or email..."
        statusFilter={statusFilter}
        onStatusFilterChange={(val) => {
          setStatusFilter(val);
          setPage(1);
        }}
        extraFilters={
          <>
            <select
              aria-label="Role filter"
              value={roleFilter}
              onChange={(e) => {
                setRoleFilter(e.target.value as RoleCode | "");
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm text-[#252B28] focus:border-[#477A65] focus:outline-none"
            >
              <option value="">All Roles</option>
              {roles.map((r) => (
                <option key={r.id} value={r.code}>
                  {r.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Branch scope filter"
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
          <div className="p-6 text-sm text-[#858D88]">Loading users...</div>
        ) : items.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#858D88]">
            No users match your current filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                <tr>
                  <th className="px-5 py-3">User</th>
                  <th className="px-5 py-3">Role</th>
                  <th className="px-5 py-3">Linked Employee</th>
                  <th className="px-5 py-3">Assigned Branches</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8ECE9]">
                {items.map((u) => (
                  <tr key={u.id} className="hover:bg-[#F7F8F6]/50">
                    <td className="px-5 py-3.5">
                      <p className="font-medium text-[#252B28]">{u.full_name}</p>
                      <p className="text-xs text-[#858D88]">{u.email}</p>
                    </td>
                    <td className="px-5 py-3.5">
                      <span className="rounded-full bg-[#477A65]/10 px-2.5 py-0.5 text-xs font-medium text-[#477A65]">
                        {u.role.name}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-[#252B28]">
                      {u.employee
                        ? `${u.employee.full_name} (${u.employee.employee_code})`
                        : "—"}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-[#858D88]">
                      {u.role.code === "super_admin"
                        ? "All Branches"
                        : u.assigned_branches.length > 0
                        ? u.assigned_branches.map((b) => b.code).join(", ")
                        : "—"}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge active={u.is_active} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setDetailItem(u)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                        >
                          <Eye className="h-3.5 w-3.5 text-[#858D88]" />
                          View
                        </button>
                        <button
                          type="button"
                          onClick={() => openEdit(u)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                        >
                          <Pencil className="h-3.5 w-3.5 text-[#858D88]" />
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setResetTarget(u);
                            setResetPassword("");
                            setResetError(null);
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#858D88] hover:bg-[#F7F8F6] hover:text-[#252B28]"
                        >
                          <KeyRound className="h-3.5 w-3.5" />
                          Reset Password
                        </button>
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

      {/* Create / Edit User Modal */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? "Edit User & Role Assignment" : "Create User Account"}
        maxWidthClass="max-w-xl"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Full Name *</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Email *</label>
              <input
                type="email"
                required
                disabled={Boolean(editing)}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm disabled:bg-[#F7F8F6] focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          {!editing && (
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Password *</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                System Role *
              </label>
              <select
                value={roleCode}
                onChange={(e) => setRoleCode(e.target.value as RoleCode)}
                disabled={editing?.id === currentUser?.id}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm disabled:bg-[#F7F8F6] focus:border-[#477A65] focus:outline-none"
              >
                {assignableRoles.map((r) => (
                  <option key={r.id} value={r.code}>
                    {r.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                Link Employee Record (Optional)
              </label>
              <select
                value={employeeId}
                onChange={(e) => setEmployeeId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              >
                <option value="">No linked employee</option>
                {editing?.employee && (
                  <option value={editing.employee.id}>
                    {editing.employee.full_name} ({editing.employee.employee_code})
                  </option>
                )}
                {unlinkedEmployees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.full_name} ({emp.employee_code})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {branches.length > 0 && roleCode !== "super_admin" && (
            <div>
              <p className="mb-2 text-xs font-medium text-[#252B28]">
                Assigned Branch Scopes (for Admin / Branch Manager access)
              </p>
              <div className="grid max-h-36 gap-2 overflow-y-auto rounded-lg border border-[#E8ECE9] p-3 sm:grid-cols-2">
                {branches.map((b) => (
                  <label key={b.id} className="flex items-center gap-2 text-xs text-[#252B28]">
                    <input
                      type="checkbox"
                      checked={branchIds.includes(b.id)}
                      onChange={() => toggleBranchScope(b.id)}
                      className="h-3.5 w-3.5 accent-[#477A65]"
                    />
                    <span>
                      {b.name} ({b.code})
                    </span>
                  </label>
                ))}
              </div>
            </div>
          )}

          <label className="flex items-center gap-2 text-sm text-[#252B28]">
            <input
              type="checkbox"
              checked={isActive}
              disabled={editing?.id === currentUser?.id}
              onChange={(e) => setIsActive(e.target.checked)}
              className="h-4 w-4 accent-[#477A65]"
            />
            Account is active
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
              {submitting ? "Saving..." : editing ? "Save Changes" : "Create User"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Detail Modal */}
      <Modal
        open={Boolean(detailItem)}
        onClose={() => setDetailItem(null)}
        title={detailItem?.full_name || "User Details"}
        subtitle={detailItem?.email}
      >
        {detailItem && (
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Status</dt>
              <dd><StatusBadge active={detailItem.is_active} /></dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Role</dt>
              <dd className="font-medium text-[#477A65]">{detailItem.role.name}</dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Linked Employee</dt>
              <dd className="text-[#252B28]">
                {detailItem.employee
                  ? `${detailItem.employee.full_name} (${detailItem.employee.employee_code})`
                  : "—"}
              </dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Assigned Branches</dt>
              <dd className="text-right text-[#252B28]">
                {detailItem.role.code === "super_admin"
                  ? "All Branches"
                  : detailItem.assigned_branches.map((b) => b.name).join(", ") || "—"}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#858D88]">Last Login</dt>
              <dd className="text-[#252B28]">
                {detailItem.last_login_at
                  ? new Date(detailItem.last_login_at).toLocaleString()
                  : "Never"}
              </dd>
            </div>
          </dl>
        )}
      </Modal>

      {/* Reset Password Modal */}
      <Modal
        open={Boolean(resetTarget)}
        onClose={() => setResetTarget(null)}
        title="Reset User Password"
        subtitle={resetTarget ? `${resetTarget.full_name} (${resetTarget.email})` : undefined}
      >
        <form onSubmit={handleResetPassword} className="space-y-4">
          {resetError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {resetError}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">New Password *</label>
            <input
              type="password"
              required
              minLength={8}
              value={resetPassword}
              onChange={(e) => setResetPassword(e.target.value)}
              placeholder="Minimum 8 characters"
              className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setResetTarget(null)}
              className="rounded-lg border border-[#E8ECE9] px-4 py-2 text-sm font-medium text-[#252B28] hover:bg-[#F7F8F6]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={resetting}
              className="rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {resetting ? "Resetting..." : "Reset Password"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
