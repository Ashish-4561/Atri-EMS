import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Eye, FolderTree, Pencil, Plus } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { FilterBar } from "../components/ui/FilterBar";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { DepartmentOut, DepartmentPayload } from "../types/organization";

const EMPTY_FORM: DepartmentPayload = {
  code: "",
  name: "",
  description: "",
  is_active: true,
};

export function DepartmentsPage() {
  const { hasRole } = useAuth();
  const canManage = hasRole("super_admin", "admin");

  const [items, setItems] = useState<DepartmentOut[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<DepartmentOut | null>(null);
  const [form, setForm] = useState<DepartmentPayload>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [detailItem, setDetailItem] = useState<DepartmentOut | null>(null);

  const loadDepartments = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listDepartments({
        search: search || undefined,
        is_active: statusFilter === "" ? "" : statusFilter === "true",
        page,
        page_size: pageSize,
      });
      setItems(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load departments.");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, page]);

  useEffect(() => {
    void loadDepartments();
  }, [loadDepartments]);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(dept: DepartmentOut) {
    setEditing(dept);
    setForm({
      code: dept.code,
      name: dept.name,
      description: dept.description ?? "",
      is_active: dept.is_active,
    });
    setFormError(null);
    setFormOpen(true);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);

    const payload: DepartmentPayload = {
      code: form.code,
      name: form.name,
      description: form.description || null,
      is_active: form.is_active,
    };

    try {
      if (editing) {
        await apiClient.updateDepartment(editing.id, payload);
      } else {
        await apiClient.createDepartment(payload);
      }
      setFormOpen(false);
      await loadDepartments();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to save department.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleActive(dept: DepartmentOut) {
    try {
      await apiClient.updateDepartment(dept.id, { is_active: !dept.is_active });
      await loadDepartments();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update department.");
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        icon={FolderTree}
        title="Department Management"
        subtitle="Organize operational units such as Bridal Sales, Inventory, Billing, and Accounts."
        action={
          canManage && (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
            >
              <Plus className="h-4 w-4" />
              Add Department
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
        searchPlaceholder="Search by department code or name..."
        statusFilter={statusFilter}
        onStatusFilterChange={(val) => {
          setStatusFilter(val);
          setPage(1);
        }}
      />

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        {loading ? (
          <div className="p-6 text-sm text-[#858D88]">Loading departments...</div>
        ) : items.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#858D88]">
            No departments match your current filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                <tr>
                  <th className="px-5 py-3">Code</th>
                  <th className="px-5 py-3">Department Name</th>
                  <th className="px-5 py-3">Description</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8ECE9]">
                {items.map((dept) => (
                  <tr key={dept.id} className="hover:bg-[#F7F8F6]/50">
                    <td className="px-5 py-3.5">
                      <code className="rounded bg-[#F7F8F6] px-2 py-0.5 text-xs font-medium text-[#477A65]">
                        {dept.code}
                      </code>
                    </td>
                    <td className="px-5 py-3.5 font-medium text-[#252B28]">{dept.name}</td>
                    <td className="px-5 py-3.5 text-[#858D88]">{dept.description || "—"}</td>
                    <td className="px-5 py-3.5">
                      <StatusBadge active={dept.is_active} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setDetailItem(dept)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                        >
                          <Eye className="h-3.5 w-3.5 text-[#858D88]" />
                          View
                        </button>
                        {canManage && (
                          <>
                            <button
                              type="button"
                              onClick={() => openEdit(dept)}
                              className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                            >
                              <Pencil className="h-3.5 w-3.5 text-[#858D88]" />
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleToggleActive(dept)}
                              className="rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#858D88] hover:bg-[#F7F8F6] hover:text-[#252B28]"
                            >
                              {dept.is_active ? "Deactivate" : "Activate"}
                            </button>
                          </>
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

      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? "Edit Department" : "Create Department"}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Code *</label>
              <input
                type="text"
                required
                value={form.code}
                onChange={(e) => setForm({ ...form, code: e.target.value })}
                placeholder="SALES"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Name *</label>
              <input
                type="text"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="Bridal Sales"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">Description</label>
            <textarea
              rows={3}
              value={form.description ?? ""}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
            />
          </div>

          <label className="flex items-center gap-2 text-sm text-[#252B28]">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              className="h-4 w-4 accent-[#477A65]"
            />
            Department is active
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
              {submitting ? "Saving..." : editing ? "Save Changes" : "Create Department"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(detailItem)}
        onClose={() => setDetailItem(null)}
        title={detailItem?.name || "Department Details"}
        subtitle={detailItem ? `Code: ${detailItem.code}` : undefined}
      >
        {detailItem && (
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Status</dt>
              <dd><StatusBadge active={detailItem.is_active} /></dd>
            </div>
            <div>
              <dt className="text-[#858D88]">Description</dt>
              <dd className="mt-1 text-[#252B28]">{detailItem.description || "—"}</dd>
            </div>
          </dl>
        )}
      </Modal>
    </div>
  );
}
