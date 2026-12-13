import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Building2, Eye, Pencil, Plus } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { FilterBar } from "../components/ui/FilterBar";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { BranchOut, BranchPayload } from "../types/organization";

const EMPTY_FORM: BranchPayload = {
  code: "",
  name: "",
  city: "",
  state: "",
  address: "",
  phone: "",
  email: "",
  is_active: true,
};

export function BranchesPage() {
  const { hasRole } = useAuth();
  const canManage = hasRole("super_admin", "admin");

  const [items, setItems] = useState<BranchOut[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<BranchOut | null>(null);
  const [form, setForm] = useState<BranchPayload>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [detailItem, setDetailItem] = useState<BranchOut | null>(null);

  const loadBranches = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listBranches({
        search: search || undefined,
        is_active: statusFilter === "" ? "" : statusFilter === "true",
        page,
        page_size: pageSize,
      });
      setItems(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load branches.");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, page]);

  useEffect(() => {
    void loadBranches();
  }, [loadBranches]);

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(branch: BranchOut) {
    setEditing(branch);
    setForm({
      code: branch.code,
      name: branch.name,
      city: branch.city ?? "",
      state: branch.state ?? "",
      address: branch.address ?? "",
      phone: branch.phone ?? "",
      email: branch.email ?? "",
      is_active: branch.is_active,
    });
    setFormError(null);
    setFormOpen(true);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);

    const payload: BranchPayload = {
      code: form.code,
      name: form.name,
      city: form.city || null,
      state: form.state || null,
      address: form.address || null,
      phone: form.phone || null,
      email: form.email || null,
      is_active: form.is_active,
    };

    try {
      if (editing) {
        await apiClient.updateBranch(editing.id, payload);
      } else {
        await apiClient.createBranch(payload);
      }
      setFormOpen(false);
      await loadBranches();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to save branch.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleActive(branch: BranchOut) {
    try {
      await apiClient.updateBranch(branch.id, { is_active: !branch.is_active });
      await loadBranches();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update branch status.");
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        icon={Building2}
        title="Branch Management"
        subtitle="Manage branches, offices, and operational locations across your organization."
        action={
          canManage && (
            <button
              type="button"
              onClick={openCreate}
              className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#3b6755]"
            >
              <Plus className="h-4 w-4" />
              Add Branch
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
        searchPlaceholder="Search by branch code, name, or city..."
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
          <div className="p-6 text-sm text-[#858D88]">Loading branches...</div>
        ) : items.length === 0 ? (
          <div className="p-8 text-center text-sm text-[#858D88]">
            No branches match your current filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                <tr>
                  <th className="px-5 py-3">Code</th>
                  <th className="px-5 py-3">Branch Name</th>
                  <th className="px-5 py-3">Location</th>
                  <th className="px-5 py-3">Contact</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8ECE9]">
                {items.map((branch) => (
                  <tr key={branch.id} className="hover:bg-[#F7F8F6]/50">
                    <td className="px-5 py-3.5">
                      <code className="rounded bg-[#F7F8F6] px-2 py-0.5 text-xs font-medium text-[#477A65]">
                        {branch.code}
                      </code>
                    </td>
                    <td className="px-5 py-3.5 font-medium text-[#252B28]">{branch.name}</td>
                    <td className="px-5 py-3.5 text-[#858D88]">
                      {[branch.city, branch.state].filter(Boolean).join(", ") || "—"}
                    </td>
                    <td className="px-5 py-3.5 text-[#858D88]">
                      {branch.phone || branch.email || "—"}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge active={branch.is_active} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setDetailItem(branch)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                        >
                          <Eye className="h-3.5 w-3.5 text-[#858D88]" />
                          View
                        </button>
                        {canManage && (
                          <>
                            <button
                              type="button"
                              onClick={() => openEdit(branch)}
                              className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                            >
                              <Pencil className="h-3.5 w-3.5 text-[#858D88]" />
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleToggleActive(branch)}
                              className="rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#858D88] hover:bg-[#F7F8F6] hover:text-[#252B28]"
                            >
                              {branch.is_active ? "Deactivate" : "Activate"}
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
        title={editing ? "Edit Branch" : "Create Branch"}
        subtitle="Branch codes are automatically normalized to uppercase."
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {formError}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Branch Code *</label>
              <input
                type="text"
                required
                value={form.code}
                onChange={(e) => setForm({ ...form, code: e.target.value })}
                placeholder="DJJ-HO"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Branch Name *</label>
              <input
                type="text"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="Mumbai Flagship Showroom"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">City</label>
              <input
                type="text"
                value={form.city ?? ""}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">State</label>
              <input
                type="text"
                value={form.state ?? ""}
                onChange={(e) => setForm({ ...form, state: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Phone</label>
              <input
                type="text"
                value={form.phone ?? ""}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Email</label>
              <input
                type="email"
                value={form.email ?? ""}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">Address</label>
            <textarea
              rows={2}
              value={form.address ?? ""}
              onChange={(e) => setForm({ ...form, address: e.target.value })}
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
            Branch is active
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
              {submitting ? "Saving..." : editing ? "Save Changes" : "Create Branch"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(detailItem)}
        onClose={() => setDetailItem(null)}
        title={detailItem?.name || "Branch Details"}
        subtitle={detailItem ? `Code: ${detailItem.code}` : undefined}
      >
        {detailItem && (
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Status</dt>
              <dd><StatusBadge active={detailItem.is_active} /></dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">City / State</dt>
              <dd className="text-[#252B28]">
                {[detailItem.city, detailItem.state].filter(Boolean).join(", ") || "—"}
              </dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Phone</dt>
              <dd className="text-[#252B28]">{detailItem.phone || "—"}</dd>
            </div>
            <div className="flex justify-between border-b border-[#E8ECE9] pb-2">
              <dt className="text-[#858D88]">Email</dt>
              <dd className="text-[#252B28]">{detailItem.email || "—"}</dd>
            </div>
            <div>
              <dt className="text-[#858D88]">Address</dt>
              <dd className="mt-1 text-[#252B28]">{detailItem.address || "—"}</dd>
            </div>
          </dl>
        )}
      </Modal>
    </div>
  );
}
