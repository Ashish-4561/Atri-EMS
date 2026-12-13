import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Clock, Pencil, Plus } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import type { TaskSessionOut, TaskSessionPayload } from "../types/tasks";

const EMPTY_FORM: TaskSessionPayload = {
  code: "",
  name: "",
  start_time: "",
  end_time: "",
  display_order: 0,
  is_active: true,
};

export function SessionsPage() {
  const [sessions, setSessions] = useState<TaskSessionOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<TaskSessionOut | null>(null);
  const [form, setForm] = useState<TaskSessionPayload>(EMPTY_FORM);
  const [anytime, setAnytime] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const loadSessions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.listSessions();
      setSessions(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load task sessions.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSessions();
  }, [loadSessions]);

  function openCreate() {
    setEditing(null);
    setForm({ ...EMPTY_FORM, display_order: sessions.length + 1 });
    setAnytime(false);
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(s: TaskSessionOut) {
    setEditing(s);
    const isAny = !s.start_time && !s.end_time;
    setAnytime(isAny);
    setForm({
      code: s.code,
      name: s.name,
      start_time: s.start_time ? s.start_time.slice(0, 5) : "",
      end_time: s.end_time ? s.end_time.slice(0, 5) : "",
      display_order: s.display_order,
      is_active: s.is_active,
    });
    setFormError(null);
    setFormOpen(true);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setSubmitting(true);

    const payload: TaskSessionPayload = {
      code: form.code,
      name: form.name,
      start_time: anytime ? null : form.start_time || null,
      end_time: anytime ? null : form.end_time || null,
      clear_times: anytime,
      display_order: Number(form.display_order) || 0,
      is_active: form.is_active,
    };

    try {
      if (editing) {
        await apiClient.updateSession(editing.id, payload);
      } else {
        await apiClient.createSession(payload);
      }
      setFormOpen(false);
      await loadSessions();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Failed to save session.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleActive(s: TaskSessionOut) {
    try {
      await apiClient.updateSession(s.id, { is_active: !s.is_active });
      await loadSessions();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update session.");
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        icon={Clock}
        title="Configurable Task Sessions"
        subtitle="Configure daily operational time slots used for tasks and checklists."
        action={
          <button
            type="button"
            onClick={openCreate}
            className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
          >
            <Plus className="h-4 w-4" />
            Add Session
          </button>
        }
      />

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
        {loading ? (
          <div className="p-6 text-sm text-[#858D88]">Loading sessions...</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                <tr>
                  <th className="px-5 py-3">Order</th>
                  <th className="px-5 py-3">Code</th>
                  <th className="px-5 py-3">Session Name</th>
                  <th className="px-5 py-3">Time Window</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8ECE9]">
                {sessions.map((s) => (
                  <tr key={s.id} className="hover:bg-[#F7F8F6]/50">
                    <td className="px-5 py-3.5 text-[#858D88]">{s.display_order}</td>
                    <td className="px-5 py-3.5">
                      <code className="rounded bg-[#F7F8F6] px-2 py-0.5 text-xs font-medium text-[#477A65]">
                        {s.code}
                      </code>
                    </td>
                    <td className="px-5 py-3.5 font-medium text-[#252B28]">{s.name}</td>
                    <td className="px-5 py-3.5 text-[#858D88]">
                      {s.start_time && s.end_time
                        ? `${s.start_time.slice(0, 5)} – ${s.end_time.slice(0, 5)}`
                        : "Flexible / Anytime"}
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge active={s.is_active} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => openEdit(s)}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                        >
                          <Pencil className="h-3.5 w-3.5 text-[#858D88]" />
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleToggleActive(s)}
                          className="rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#858D88] hover:bg-[#F7F8F6] hover:text-[#252B28]"
                        >
                          {s.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? "Edit Task Session" : "Create Task Session"}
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
                placeholder="SESSION_11_15"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                Display Name *
              </label>
              <input
                type="text"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="11 AM – 3 PM"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm text-[#252B28]">
            <input
              type="checkbox"
              checked={anytime}
              onChange={(e) => setAnytime(e.target.checked)}
              className="h-4 w-4 accent-[#477A65]"
            />
            Flexible slot (no fixed start/end time)
          </label>

          {!anytime && (
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-[#252B28]">Start Time</label>
                <input
                  type="time"
                  required
                  value={form.start_time ?? ""}
                  onChange={(e) => setForm({ ...form, start_time: e.target.value })}
                  className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#252B28]">End Time</label>
                <input
                  type="time"
                  required
                  value={form.end_time ?? ""}
                  onChange={(e) => setForm({ ...form, end_time: e.target.value })}
                  className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
                />
              </div>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                Display Order
              </label>
              <input
                type="number"
                min={0}
                value={form.display_order}
                onChange={(e) => setForm({ ...form, display_order: Number(e.target.value) })}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm focus:border-[#477A65] focus:outline-none"
              />
            </div>
            <div className="flex items-end pb-2">
              <label className="flex items-center gap-2 text-sm text-[#252B28]">
                <input
                  type="checkbox"
                  checked={form.is_active}
                  onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                  className="h-4 w-4 accent-[#477A65]"
                />
                Session is active
              </label>
            </div>
          </div>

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
              {submitting ? "Saving..." : editing ? "Save Changes" : "Create Session"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
