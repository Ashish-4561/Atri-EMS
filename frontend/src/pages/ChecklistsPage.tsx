import { useCallback, useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, ClipboardCheck, ListChecks, Plus, Trash2 } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { ChecklistStatusBadge } from "../components/tasks/TaskBadges";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { BranchOut, DepartmentOut, EmployeeOut } from "../types/organization";
import type {
  ChecklistInstanceOut,
  ChecklistInstanceStatus,
  ChecklistTemplateItemPayload,
  ChecklistTemplateOut,
  TaskSessionOut,
} from "../types/tasks";

type ChecklistTab = "instances" | "templates";

export function ChecklistsPage() {
  const { hasRole } = useAuth();
  const canManageTemplates = hasRole(
    "super_admin",
    "admin",
    "branch_manager",
    "department_manager"
  );

  const [tab, setTab] = useState<ChecklistTab>("instances");
  const [branches, setBranches] = useState<BranchOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentOut[]>([]);
  const [employees, setEmployees] = useState<EmployeeOut[]>([]);
  const [sessions, setSessions] = useState<TaskSessionOut[]>([]);

  // Instances state
  const [instances, setInstances] = useState<ChecklistInstanceOut[]>([]);
  const [instTotal, setInstTotal] = useState(0);
  const [instPages, setInstPages] = useState(1);
  const [instPage, setInstPage] = useState(1);
  const [instBranchFilter, setInstBranchFilter] = useState("");
  const [instDateFilter, setInstDateFilter] = useState("");
  const [instStatusFilter, setInstStatusFilter] = useState<ChecklistInstanceStatus | "">("");
  const [instLoading, setInstLoading] = useState(true);
  const [instError, setInstError] = useState<string | null>(null);
  const [activeInstance, setActiveInstance] = useState<ChecklistInstanceOut | null>(null);

  // Generate instance modal
  const [genOpen, setGenOpen] = useState(false);
  const [genTemplateId, setGenTemplateId] = useState("");
  const [genBranchId, setGenBranchId] = useState("");
  const [genDate, setGenDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [genEmployeeId, setGenEmployeeId] = useState("");
  const [genError, setGenError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);

  // Templates state
  const [templates, setTemplates] = useState<ChecklistTemplateOut[]>([]);
  const [tmplLoading, setTmplLoading] = useState(true);
  const [tmplError, setTmplError] = useState<string | null>(null);

  const [tmplModalOpen, setTmplModalOpen] = useState(false);
  const [tmplCode, setTmplCode] = useState("");
  const [tmplTitle, setTmplTitle] = useState("");
  const [tmplDesc, setTmplDesc] = useState("");
  const [tmplBranchId, setTmplBranchId] = useState("");
  const [tmplDeptId, setTmplDeptId] = useState("");
  const [tmplSessionId, setTmplSessionId] = useState("");
  const [tmplItems, setTmplItems] = useState<ChecklistTemplateItemPayload[]>([
    { title: "", sort_order: 1, is_required: true, is_active: true },
  ]);
  const [tmplFormError, setTmplFormError] = useState<string | null>(null);
  const [savingTmpl, setSavingTmpl] = useState(false);

  const [itemModalTemplate, setItemModalTemplate] = useState<ChecklistTemplateOut | null>(null);
  const [newItemTitle, setNewItemTitle] = useState("");
  const [newItemRequired, setNewItemRequired] = useState(true);
  const [addingItem, setAddingItem] = useState(false);

  useEffect(() => {
    Promise.allSettled([
      apiClient.listBranches({ page: 1, page_size: 100, is_active: true }),
      apiClient.listDepartments({ page: 1, page_size: 100, is_active: true }),
      apiClient.listEmployees({ page: 1, page_size: 100, is_active: true }),
      apiClient.listSessions(true),
    ]).then(([b, d, e, s]) => {
      if (b.status === "fulfilled") setBranches(b.value.items);
      if (d.status === "fulfilled") setDepartments(d.value.items);
      if (e.status === "fulfilled") setEmployees(e.value.items);
      if (s.status === "fulfilled") setSessions(s.value);
    });
  }, []);

  const loadInstances = useCallback(async () => {
    setInstLoading(true);
    setInstError(null);
    try {
      const res = await apiClient.listChecklistInstances({
        branch_id: instBranchFilter || undefined,
        scheduled_date: instDateFilter || undefined,
        status: instStatusFilter || undefined,
        page: instPage,
        page_size: 10,
      });
      setInstances(res.items);
      setInstTotal(res.total);
      setInstPages(res.total_pages);
    } catch (err) {
      setInstError(err instanceof ApiError ? err.message : "Failed to load daily checklists.");
    } finally {
      setInstLoading(false);
    }
  }, [instBranchFilter, instDateFilter, instStatusFilter, instPage]);

  const loadTemplates = useCallback(async () => {
    setTmplLoading(true);
    setTmplError(null);
    try {
      const res = await apiClient.listChecklistTemplates({ page: 1, page_size: 50 });
      setTemplates(res.items);
    } catch (err) {
      setTmplError(err instanceof ApiError ? err.message : "Failed to load templates.");
    } finally {
      setTmplLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadInstances();
    void loadTemplates();
  }, [loadInstances, loadTemplates]);

  async function handleToggleItem(instanceId: string, itemId: string, nextCompleted: boolean) {
    try {
      const updated = await apiClient.toggleChecklistItem(instanceId, itemId, nextCompleted);
      setActiveInstance(updated);
      setInstances((prev) => prev.map((inst) => (inst.id === updated.id ? updated : inst)));
    } catch (err) {
      setInstError(err instanceof ApiError ? err.message : "Failed to update checklist item.");
    }
  }

  function openGenerateModal() {
    setGenTemplateId(templates[0]?.id ?? "");
    setGenBranchId(templates[0]?.branch_id ?? branches[0]?.id ?? "");
    setGenDate(new Date().toISOString().slice(0, 10));
    setGenEmployeeId("");
    setGenError(null);
    setGenOpen(true);
  }

  async function handleGenerateInstance(e: FormEvent) {
    e.preventDefault();
    setGenError(null);
    setGenerating(true);
    try {
      await apiClient.generateChecklistInstance({
        template_id: genTemplateId,
        branch_id: genBranchId || null,
        scheduled_date: genDate,
        assigned_employee_id: genEmployeeId || null,
      });
      setGenOpen(false);
      await loadInstances();
    } catch (err) {
      setGenError(err instanceof ApiError ? err.message : "Failed to generate checklist.");
    } finally {
      setGenerating(false);
    }
  }

  async function handleCreateTemplate(e: FormEvent) {
    e.preventDefault();
    setTmplFormError(null);
    const validItems = tmplItems.filter((item) => item.title.trim().length >= 2);
    if (validItems.length === 0) {
      setTmplFormError("Add at least one checklist item.");
      return;
    }

    setSavingTmpl(true);
    try {
      await apiClient.createChecklistTemplate({
        code: tmplCode,
        title: tmplTitle,
        description: tmplDesc || null,
        branch_id: tmplBranchId || null,
        department_id: tmplDeptId || null,
        session_id: tmplSessionId || null,
        is_active: true,
        items: validItems.map((item, idx) => ({
          ...item,
          title: item.title.trim(),
          sort_order: idx + 1,
        })),
      });
      setTmplModalOpen(false);
      await loadTemplates();
    } catch (err) {
      setTmplFormError(err instanceof ApiError ? err.message : "Failed to create template.");
    } finally {
      setSavingTmpl(false);
    }
  }

  async function handleAddTemplateItem(e: FormEvent) {
    e.preventDefault();
    if (!itemModalTemplate || !newItemTitle.trim()) {
      return;
    }
    setAddingItem(true);
    try {
      await apiClient.addChecklistTemplateItem(itemModalTemplate.id, {
        title: newItemTitle.trim(),
        sort_order: itemModalTemplate.items.length + 1,
        is_required: newItemRequired,
        is_active: true,
      });
      setNewItemTitle("");
      await loadTemplates();
      const refreshed = (await apiClient.listChecklistTemplates({ page: 1, page_size: 50 })).items;
      const updated = refreshed.find((t) => t.id === itemModalTemplate.id) ?? null;
      setItemModalTemplate(updated);
    } finally {
      setAddingItem(false);
    }
  }

  async function handleToggleTemplateItemActive(
    templateId: string,
    itemId: string,
    currentActive: boolean
  ) {
    await apiClient.updateChecklistTemplateItem(templateId, itemId, { is_active: !currentActive });
    const refreshed = (await apiClient.listChecklistTemplates({ page: 1, page_size: 50 })).items;
    setTemplates(refreshed);
    if (itemModalTemplate?.id === templateId) {
      setItemModalTemplate(refreshed.find((t) => t.id === templateId) ?? null);
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        icon={ClipboardCheck}
        title="Daily Checklists"
        subtitle="Manage reusable checklist templates and track daily showroom execution."
        action={
          canManageTemplates && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={openGenerateModal}
                className="inline-flex items-center gap-2 rounded-lg border border-[#477A65] bg-white px-3.5 py-2 text-sm font-medium text-[#477A65] hover:bg-[#477A65]/5"
              >
                <ListChecks className="h-4 w-4" />
                Generate Daily Checklist
              </button>
              <button
                type="button"
                onClick={() => {
                  setTmplCode("");
                  setTmplTitle("");
                  setTmplDesc("");
                  setTmplBranchId("");
                  setTmplDeptId("");
                  setTmplSessionId("");
                  setTmplItems([{ title: "", sort_order: 1, is_required: true, is_active: true }]);
                  setTmplFormError(null);
                  setTmplModalOpen(true);
                }}
                className="inline-flex items-center gap-2 rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
              >
                <Plus className="h-4 w-4" />
                New Template
              </button>
            </div>
          )
        }
      />

      {/* Tabs */}
      <div className="flex gap-2 border-b border-[#E8ECE9] pb-3">
        <button
          type="button"
          onClick={() => setTab("instances")}
          className={`rounded-lg px-4 py-2 text-sm font-medium ${
            tab === "instances"
              ? "bg-[#477A65] text-white"
              : "border border-[#E8ECE9] bg-white text-[#252B28]"
          }`}
        >
          Daily Instances ({instTotal})
        </button>
        <button
          type="button"
          onClick={() => setTab("templates")}
          className={`rounded-lg px-4 py-2 text-sm font-medium ${
            tab === "templates"
              ? "bg-[#477A65] text-white"
              : "border border-[#E8ECE9] bg-white text-[#252B28]"
          }`}
        >
          Checklist Templates ({templates.length})
        </button>
      </div>

      {tab === "instances" ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3 rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
            <select
              aria-label="Checklist branch filter"
              value={instBranchFilter}
              onChange={(e) => {
                setInstBranchFilter(e.target.value);
                setInstPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
            >
              <option value="">All Branches</option>
              {branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <input
              type="date"
              aria-label="Checklist date filter"
              value={instDateFilter}
              onChange={(e) => {
                setInstDateFilter(e.target.value);
                setInstPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
            />
            <select
              aria-label="Checklist status filter"
              value={instStatusFilter}
              onChange={(e) => {
                setInstStatusFilter(e.target.value as ChecklistInstanceStatus | "");
                setInstPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
            >
              <option value="">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="in_progress">In Progress</option>
              <option value="completed">Completed</option>
            </select>
          </div>

          {instError && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {instError}
            </div>
          )}

          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            {instLoading ? (
              <div className="p-6 text-sm text-[#858D88]">Loading daily checklists...</div>
            ) : instances.length === 0 ? (
              <div className="p-8 text-center text-sm text-[#858D88]">
                No daily checklists generated for the selected filters.
              </div>
            ) : (
              <div className="divide-y divide-[#E8ECE9]">
                {instances.map((inst) => (
                  <div
                    key={inst.id}
                    className="flex flex-wrap items-center justify-between gap-4 px-5 py-4 hover:bg-[#F7F8F6]/50"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <code className="rounded bg-[#F7F8F6] px-2 py-0.5 text-xs text-[#477A65]">
                          {inst.template.code}
                        </code>
                        <p className="font-medium text-[#252B28]">{inst.template.title}</p>
                        <ChecklistStatusBadge status={inst.status} />
                      </div>
                      <p className="text-xs text-[#858D88]">
                        {inst.branch.name}
                        {inst.department ? ` • ${inst.department.name}` : ""} • Date:{" "}
                        {inst.scheduled_date}
                        {inst.assigned_employee ? ` • ${inst.assigned_employee.full_name}` : ""}
                      </p>
                    </div>

                    <div className="flex items-center gap-4">
                      <div className="w-36">
                        <div className="mb-1 flex justify-between text-xs text-[#858D88]">
                          <span>
                            {inst.completed_items}/{inst.total_items} items
                          </span>
                          <span className="font-medium text-[#252B28]">
                            {inst.progress_percent}%
                          </span>
                        </div>
                        <div className="h-2 overflow-hidden rounded-full bg-[#E8ECE9]">
                          <div
                            className="h-full bg-[#477A65] transition-all"
                            style={{ width: `${inst.progress_percent}%` }}
                          />
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => setActiveInstance(inst)}
                        className="rounded-lg bg-[#477A65] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#3b6755]"
                      >
                        Open Checklist
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
            <Pagination
              page={instPage}
              pageSize={10}
              total={instTotal}
              totalPages={instPages}
              onPageChange={setInstPage}
            />
          </div>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
          {tmplError && (
            <div className="p-4 text-sm text-red-700">{tmplError}</div>
          )}
          {tmplLoading ? (
            <div className="p-6 text-sm text-[#858D88]">Loading checklist templates...</div>
          ) : templates.length === 0 ? (
            <div className="p-8 text-center text-sm text-[#858D88]">
              No checklist templates created yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#E8ECE9] bg-[#F7F8F6] text-xs font-medium tracking-wide text-[#858D88] uppercase">
                  <tr>
                    <th className="px-5 py-3">Code</th>
                    <th className="px-5 py-3">Template</th>
                    <th className="px-5 py-3">Scope</th>
                    <th className="px-5 py-3">Items</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {templates.map((tmpl) => (
                    <tr key={tmpl.id} className="hover:bg-[#F7F8F6]/50">
                      <td className="px-5 py-3.5">
                        <code className="rounded bg-[#F7F8F6] px-2 py-0.5 text-xs text-[#477A65]">
                          {tmpl.code}
                        </code>
                      </td>
                      <td className="px-5 py-3.5 font-medium text-[#252B28]">{tmpl.title}</td>
                      <td className="px-5 py-3.5 text-xs text-[#858D88]">
                        {tmpl.branch?.name || "All Branches"} •{" "}
                        {tmpl.department?.name || "All Departments"}
                      </td>
                      <td className="px-5 py-3.5 text-[#252B28]">
                        {tmpl.items.filter((i) => i.is_active).length} active item(s)
                      </td>
                      <td className="px-5 py-3.5">
                        <StatusBadge active={tmpl.is_active} />
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        {canManageTemplates && (
                          <button
                            type="button"
                            onClick={() => setItemModalTemplate(tmpl)}
                            className="rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs font-medium text-[#252B28] hover:bg-[#F7F8F6]"
                          >
                            Manage Items
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Checklist Execution Modal */}
      <Modal
        open={Boolean(activeInstance)}
        onClose={() => setActiveInstance(null)}
        title={activeInstance?.template.title || "Checklist Execution"}
        subtitle={
          activeInstance
            ? `${activeInstance.branch.name} • ${activeInstance.scheduled_date} • ${activeInstance.completed_items}/${activeInstance.total_items} completed (${activeInstance.progress_percent}%)`
            : undefined
        }
        maxWidthClass="max-w-2xl"
      >
        {activeInstance && (
          <div className="space-y-4">
            <div className="h-2.5 overflow-hidden rounded-full bg-[#E8ECE9]">
              <div
                className="h-full bg-[#477A65] transition-all"
                style={{ width: `${activeInstance.progress_percent}%` }}
              />
            </div>

            <div className="divide-y divide-[#E8ECE9] rounded-xl border border-[#E8ECE9]">
              {activeInstance.items.map((item) => (
                <label
                  key={item.id}
                  className="flex cursor-pointer items-start gap-3 px-4 py-3 hover:bg-[#F7F8F6]/60"
                >
                  <input
                    type="checkbox"
                    checked={item.is_completed}
                    onChange={(e) =>
                      void handleToggleItem(activeInstance.id, item.id, e.target.checked)
                    }
                    className="mt-1 h-4 w-4 accent-[#477A65]"
                  />
                  <div className="flex-1">
                    <p
                      className={`text-sm font-medium ${
                        item.is_completed ? "text-[#858D88] line-through" : "text-[#252B28]"
                      }`}
                    >
                      {item.title}
                    </p>
                    {item.description && (
                      <p className="mt-0.5 text-xs text-[#858D88]">{item.description}</p>
                    )}
                  </div>
                  {item.is_completed && (
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-[#477A65]" />
                  )}
                </label>
              ))}
            </div>
          </div>
        )}
      </Modal>

      {/* Generate Daily Checklist Modal */}
      <Modal
        open={genOpen}
        onClose={() => setGenOpen(false)}
        title="Generate Daily Checklist Instance"
        subtitle="Duplicate instances for the same template, branch, and date are automatically prevented."
      >
        <form onSubmit={handleGenerateInstance} className="space-y-4">
          {genError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {genError}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">Template *</label>
            <select
              required
              value={genTemplateId}
              onChange={(e) => {
                const chosen = templates.find((t) => t.id === e.target.value);
                setGenTemplateId(e.target.value);
                if (chosen?.branch_id) {
                  setGenBranchId(chosen.branch_id);
                }
              }}
              className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
            >
              <option value="">Select template</option>
              {templates
                .filter((t) => t.is_active)
                .map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.title} ({t.code})
                  </option>
                ))}
            </select>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Branch *</label>
              <select
                required
                value={genBranchId}
                onChange={(e) => setGenBranchId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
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
              <label className="mb-1 block text-xs font-medium text-[#252B28]">
                Scheduled Date *
              </label>
              <input
                type="date"
                required
                value={genDate}
                onChange={(e) => setGenDate(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-[#252B28]">
              Assign Employee (Optional)
            </label>
            <select
              value={genEmployeeId}
              onChange={(e) => setGenEmployeeId(e.target.value)}
              className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
            >
              <option value="">Branch / Department Team</option>
              {employees
                .filter((emp) => !genBranchId || emp.branch_id === genBranchId)
                .map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.full_name}
                  </option>
                ))}
            </select>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setGenOpen(false)}
              className="rounded-lg border border-[#E8ECE9] px-4 py-2 text-sm font-medium text-[#252B28]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={generating}
              className="rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {generating ? "Generating..." : "Generate Checklist"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Create Template Modal */}
      <Modal
        open={tmplModalOpen}
        onClose={() => setTmplModalOpen(false)}
        title="Create Checklist Template"
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleCreateTemplate} className="space-y-4">
          {tmplFormError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {tmplFormError}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Code *</label>
              <input
                type="text"
                required
                value={tmplCode}
                onChange={(e) => setTmplCode(e.target.value)}
                placeholder="OPEN-SHOWROOM"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Title *</label>
              <input
                type="text"
                required
                value={tmplTitle}
                onChange={(e) => setTmplTitle(e.target.value)}
                placeholder="Morning Showroom Opening"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Branch</label>
              <select
                value={tmplBranchId}
                onChange={(e) => setTmplBranchId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="">All Branches</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Department</label>
              <select
                value={tmplDeptId}
                onChange={(e) => setTmplDeptId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="">All Departments</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#252B28]">Session</label>
              <select
                value={tmplSessionId}
                onChange={(e) => setTmplSessionId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-sm"
              >
                <option value="">None</option>
                {sessions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <label className="text-xs font-medium text-[#252B28]">Checklist Items *</label>
              <button
                type="button"
                onClick={() =>
                  setTmplItems((prev) => [
                    ...prev,
                    { title: "", sort_order: prev.length + 1, is_required: true, is_active: true },
                  ])
                }
                className="text-xs font-medium text-[#477A65] hover:underline"
              >
                + Add Item
              </button>
            </div>
            <div className="space-y-2">
              {tmplItems.map((item, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    type="text"
                    placeholder={`Item ${idx + 1}`}
                    value={item.title}
                    onChange={(e) =>
                      setTmplItems((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, title: e.target.value } : row))
                      )
                    }
                    className="flex-1 rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
                  />
                  {tmplItems.length > 1 && (
                    <button
                      type="button"
                      onClick={() => setTmplItems((prev) => prev.filter((_, i) => i !== idx))}
                      aria-label="Remove item"
                      className="rounded-lg border border-[#E8ECE9] p-2 text-[#858D88] hover:text-red-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setTmplModalOpen(false)}
              className="rounded-lg border border-[#E8ECE9] px-4 py-2 text-sm font-medium text-[#252B28]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingTmpl}
              className="rounded-lg bg-[#477A65] px-4 py-2 text-sm font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {savingTmpl ? "Saving..." : "Create Template"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Manage Template Items Modal */}
      <Modal
        open={Boolean(itemModalTemplate)}
        onClose={() => setItemModalTemplate(null)}
        title={itemModalTemplate?.title || "Template Items"}
        subtitle={itemModalTemplate ? `Code: ${itemModalTemplate.code}` : undefined}
      >
        {itemModalTemplate && (
          <div className="space-y-4">
            <ul className="divide-y divide-[#E8ECE9] rounded-xl border border-[#E8ECE9]">
              {itemModalTemplate.items.map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                  <span
                    className={`text-sm ${
                      item.is_active ? "text-[#252B28]" : "text-[#858D88] line-through"
                    }`}
                  >
                    {item.title}
                  </span>
                  <button
                    type="button"
                    onClick={() =>
                      void handleToggleTemplateItemActive(
                        itemModalTemplate.id,
                        item.id,
                        item.is_active
                      )
                    }
                    className="rounded-lg border border-[#E8ECE9] px-2.5 py-1 text-xs text-[#858D88] hover:text-[#252B28]"
                  >
                    {item.is_active ? "Disable" : "Enable"}
                  </button>
                </li>
              ))}
            </ul>

            <form onSubmit={handleAddTemplateItem} className="flex items-center gap-2">
              <input
                type="text"
                required
                placeholder="Add new checklist item..."
                value={newItemTitle}
                onChange={(e) => setNewItemTitle(e.target.value)}
                className="flex-1 rounded-lg border border-[#E8ECE9] px-3 py-2 text-sm"
              />
              <label className="flex items-center gap-1 text-xs text-[#858D88]">
                <input
                  type="checkbox"
                  checked={newItemRequired}
                  onChange={(e) => setNewItemRequired(e.target.checked)}
                  className="accent-[#477A65]"
                />
                Req
              </label>
              <button
                type="submit"
                disabled={addingItem}
                className="rounded-lg bg-[#477A65] px-3.5 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
              >
                Add
              </button>
            </form>
          </div>
        )}
      </Modal>
    </div>
  );
}
