import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Award, Eye, Pencil, Plus } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { FilterBar } from "../components/ui/FilterBar";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { DepartmentOut, DesignationOut, DesignationPayload } from "../types/organization";

const EMPTY_FORM: DesignationPayload = {
  code: "",
  name: "",
  description: "",
  department_id: "",
  is_active: true,
};

export function DesignationsPage() {
  const { hasRole } = useAuth();
  const canManage = hasRole("super_admin", "admin");

  const [items, setItems] = useState<DesignationOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentOut[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [search, setSearch] = useState("");
  const [departmentFilter, setDepartmentFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<DesignationOut | null>(null);
  const [form, setForm] = useState<DesignationPayload>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [detailItem, setDetailItem] = useState<DesignationOut | null>(null);

  useEffect(() => {
    apiClient
      .listDepartments({ page: 1, page_size: 100 })
      .then((res) => setDepartments(res.items))
      .catch(() => {});
  }, []);

  const loadDesignations = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listDesignations({
        search: search || undefined,
        department_id: departmentFilter || undefined,
        is_active: statusFilter === "" ? "" : statusFilter === "true",
        page,
        page_size: pageSize,
      });
      setItems(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load designations.");
    } finally {
      setLoading(false);
    }
  }, [search, departmentFilter, statusFilter, page]);

  useEffect(() => {
    void loadDesignations();
  }, [loadDesignations]);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(item: DesignationOut) {
    setEditing(item);
    setForm({
      code: item.code,
      name: item.name,
      description: item.description ?? "",
      department_id: item.department_id ?? "",
      is_active: item.is_active,
    });
    setFormError(null);
    setFormOpen(true);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);

    const payload: DesignationPayload = {
      code: form.code,
      name: form.name,
      description: form.description || null,
      department_id: form.department_id || null,
      is_active: form.is_active,
    };

    try {
      if (editing) {
        await apiClient.updateDesignation(editing.id, payload);
      } else {
        await apiClient.createDesignation(payload);
      }
      setFormOpen(false);
      await loadDesignations();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to save designation.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleActive(item: DesignationOut) {
    try {
      await apiClient.updateDesignation(item.id, { is_active: !item.is_active });
      await loadDesignations();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update designation.");
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        icon={Award}
        title="Designation Management"
        subtitle="Define job titles and optionally associate them with departments."
        action={
          canManage && (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
            >
              <Plus className="h-4 w-4" />
              Add Designation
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
        searchPlaceholder="Search by designation code or title..."
        statusFilter={statusFilter}
        onStatusFilterChange={(val) => {
          setStatusFilter(val);
          setPage(1);
        }}
        extraFilters={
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
            {departments.map((dept) => (
              <option key={dept.id} value={dept.id}>
                {dept.name}
              </option>
            ))}
          </select>
        }
      />

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        {loading ? (
          <div className="p-6 text-sm text-[#858D88]">Loading designations...</div>
        ) : items.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#858D88]">
            No designations match your current filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                <tr>
                  <th className="px-5 py-3">Code</th>
                  <th className="px-5 py-3">Designation</th>
                  <th className="px-5 py-3">Department</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8ECE9]">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-[#F7F8F6]/50">
                    <td className="px-5 py-3.5">
                      <code className="rounded bg-[#F7F8F6] px-2 py-0.5 text-xs font-medium text-[#477A65]">
                        {item.code}
                      </code>
                    </td>
                    <td className="px-5 py-3.5 font-medium text-[#252B28]">{item.name}</td>
                    <td className="px-5 py-3.5 text-[#858D88]">
                      {item.department ? item.department.name : "General"}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge active={item.is_active} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setDetailItem(item)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                        >
                          <Eye className="h-3.5 w-3.5 text-[#858D88]" />
                          View
                        </button>
                        {canManage && (
                          <>
                            <button
                              type="button"
                              onClick={() => openEdit(item)}
                              className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                            >
                              <Pencil className="h-3.5 w-3.5 text-[#858D88]" />
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleToggleActive(item)}
                              className="rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#858D88] hover:bg-[#F7F8F6] hover:text-[#252B28]"
                            >
                              {item.is_active ? "Deactivate" : "Activate"}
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
        title={editing ? "Edit Designation" : "Create Designation"}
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
                placeholder="SR-SALES"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Title *</label>
              <input
                type="text"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="Senior Sales Executive"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">
              Department (Optional)
            </label>
            <select
              value={form.department_id ?? ""}
              onChange={(e) => setForm({ ...form, department_id: e.target.value })}
              className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
            >
              <option value="">General / Cross-Department</option>
              {departments.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.name}
                </option>
              ))}
            </select>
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
            Designation is active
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
              {submitting ? "Saving..." : editing ? "Save Changes" : "Create Designation"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(detailItem)}
        onClose={() => setDetailItem(null)}
        title={detailItem?.name || "Designation Details"}
        subtitle={detailItem ? `Code: ${detailItem.code}` : undefined}
      >
        {detailItem && (
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Status</dt>
              <dd><StatusBadge active={detailItem.is_active} /></dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Department</dt>
              <dd className="text-[#252B28]">{detailItem.department?.name || "General"}</dd>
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
