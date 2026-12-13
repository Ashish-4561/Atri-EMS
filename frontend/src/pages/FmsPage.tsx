import { useCallback, useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Layers,
  Paperclip,
  Plus,
  Search,
  SkipForward,
  Trash2,
  Upload,
  Workflow,
} from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { EvidenceAttachmentList } from "../components/tasks/EvidenceAttachmentList";
import { PriorityBadge } from "../components/tasks/TaskBadges";
import { Modal } from "../components/ui/Modal";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import { useAuth } from "../context/AuthContext";
import type { RoleCode } from "../types/auth";
import type { BranchOut, DepartmentOut, EmployeeOut } from "../types/organization";
import type { TaskPriority } from "../types/tasks";
import type {
  FmsFlowCategory,
  FmsFlowInstanceOut,
  FmsFlowStatus,
  FmsFlowTemplateOut,
  FmsFormFieldSchema,
  FmsFormFieldType,
  FmsStageInstanceOut,
  FmsStageTemplatePayload,
} from "../types/fms";

type ActiveTab = "flows" | "templates";

const CATEGORY_LABELS: Record<FmsFlowCategory, string> = {
  repair: "Customer Repair & Alteration",
  hallmarking: "Hallmarking & Quality Check",
  custom_order: "Bridal & Custom Order",
  stock_transfer: "Stock Transfer / Vendor",
  general: "General Operations",
};

const FLOW_STATUS_STYLES: Record<FmsFlowStatus, string> = {
  in_progress: "bg-[#C5A45B]/15 text-[#7A6126]",
  completed: "bg-[#477A65]/15 text-[#477A65]",
  on_hold: "bg-amber-50 text-amber-800",
  cancelled: "bg-red-50 text-red-700",
};

const ROLE_LABELS: Record<RoleCode, string> = {
  super_admin: "Super Admin",
  admin: "Admin",
  branch_manager: "Branch Manager",
  department_manager: "Department Manager",
  employee: "Employee",
};

const ALLOWED_EXTS = new Set([".jpg", ".jpeg", ".png", ".webp", ".pdf"]);

export function FmsPage() {
  const { hasRole } = useAuth();
  const canLaunchFlow = hasRole(
    "super_admin",
    "admin",
    "branch_manager",
    "department_manager"
  );
  const canBuildTemplates = hasRole("super_admin", "admin", "branch_manager");
  const isSuperAdmin = hasRole("super_admin");

  const [tab, setTab] = useState<ActiveTab>("flows");

  const [templates, setTemplates] = useState<FmsFlowTemplateOut[]>([]);
  const [flows, setFlows] = useState<FmsFlowInstanceOut[]>([]);
  const [totalFlows, setTotalFlows] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [branches, setBranches] = useState<BranchOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentOut[]>([]);
  const [employees, setEmployees] = useState<EmployeeOut[]>([]);

  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<FmsFlowCategory | "">("");
  const [branchFilter, setBranchFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<FmsFlowStatus | "">("");

  // Selected flow detail & active stage execution state
  const [selectedFlow, setSelectedFlow] = useState<FmsFlowInstanceOut | null>(null);
  const [stageFormValues, setStageFormValues] = useState<Record<string, unknown>>({});
  const [handoffNotes, setHandoffNotes] = useState("");
  const [stageBusy, setStageBusy] = useState(false);
  const [stageError, setStageError] = useState<string | null>(null);
  const [stageSuccess, setStageSuccess] = useState<string | null>(null);
  const [uploadingFile, setUploadingFile] = useState(false);

  // Launch new flow modal state
  const [launchOpen, setLaunchOpen] = useState(false);
  const [launchTemplateId, setLaunchTemplateId] = useState("");
  const [launchTitle, setLaunchTitle] = useState("");
  const [launchRef, setLaunchRef] = useState("");
  const [launchParty, setLaunchParty] = useState("");
  const [launchBranchId, setLaunchBranchId] = useState("");
  const [launchDeptId, setLaunchDeptId] = useState("");
  const [launchPriority, setLaunchPriority] = useState<TaskPriority>("medium");
  const [launchNotes, setLaunchNotes] = useState("");
  const [launchBusy, setLaunchBusy] = useState(false);
  const [launchError, setLaunchError] = useState<string | null>(null);

  // Create template modal state
  const [tmplOpen, setTmplOpen] = useState(false);
  const [tmplCode, setTmplCode] = useState("");
  const [tmplName, setTmplName] = useState("");
  const [tmplCategory, setTmplCategory] = useState<FmsFlowCategory>("general");
  const [tmplBranchId, setTmplBranchId] = useState("");
  const [tmplDesc, setTmplDesc] = useState("");
  const [tmplStages, setTmplStages] = useState<FmsStageTemplatePayload[]>([
    {
      step_order: 1,
      name: "Stage 1",
      description: "",
      owner_role_code: "employee",
      sla_hours: 24,
      requires_evidence: false,
      form_fields_json: [
        { key: "notes_summary", label: "Inspection Notes", field_type: "text", required: true },
      ],
    },
  ]);
  const [tmplBusy, setTmplBusy] = useState(false);
  const [tmplError, setTmplError] = useState<string | null>(null);

  const loadMetadata = useCallback(async () => {
    try {
      const [tmplRes, branchRes, deptRes, empRes] = await Promise.all([
        apiClient.listFmsTemplates({ page_size: 100 }),
        apiClient.listBranches({ page_size: 100, is_active: true }),
        apiClient.listDepartments({ page_size: 100, is_active: true }),
        apiClient.listEmployees({ page_size: 100, is_active: true }),
      ]);
      setTemplates(tmplRes.items);
      setBranches(branchRes.items);
      setDepartments(deptRes.items);
      setEmployees(empRes.items);
      if (tmplRes.items.length > 0 && !launchTemplateId) {
        setLaunchTemplateId(tmplRes.items[0].id);
      }
      if (branchRes.items.length > 0 && !launchBranchId) {
        setLaunchBranchId(branchRes.items[0].id);
      }
    } catch {
      // Errors handled on main fetch
    }
  }, [launchBranchId, launchTemplateId]);

  const loadFlows = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listFmsFlows({
        search: search.trim() || undefined,
        category: categoryFilter || undefined,
        branch_id: branchFilter || undefined,
        status: statusFilter || undefined,
        page,
        page_size: 12,
      });
      setFlows(res.items);
      setTotalFlows(res.total);
      setTotalPages(Math.max(1, res.total_pages));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load FMS flows.");
    } finally {
      setLoading(false);
    }
  }, [branchFilter, categoryFilter, page, search, statusFilter]);

  useEffect(() => {
    void loadMetadata();
  }, [loadMetadata]);

  useEffect(() => {
    void loadFlows();
  }, [loadFlows]);

  function openFlowModal(flow: FmsFlowInstanceOut) {
    setSelectedFlow(flow);
    setStageFormValues({});
    setHandoffNotes("");
    setStageError(null);
    setStageSuccess(null);
  }

  const activeStage: FmsStageInstanceOut | null = selectedFlow
    ? selectedFlow.stages.find((s) => s.step_order === selectedFlow.current_stage_order) || null
    : null;

  async function handleLaunchSubmit(e: FormEvent) {
    e.preventDefault();
    if (!launchTemplateId || !launchBranchId) return;
    setLaunchBusy(true);
    setLaunchError(null);
    try {
      const created = await apiClient.createFmsFlow({
        template_id: launchTemplateId,
        title: launchTitle.trim(),
        reference_code: launchRef.trim() || null,
        customer_or_vendor: launchParty.trim() || null,
        branch_id: launchBranchId,
        department_id: launchDeptId || null,
        priority: launchPriority,
        notes: launchNotes.trim() || null,
      });
      setLaunchOpen(false);
      setLaunchTitle("");
      setLaunchRef("");
      setLaunchParty("");
      setLaunchNotes("");
      await loadFlows();
      openFlowModal(created);
    } catch (err) {
      setLaunchError(err instanceof ApiError ? err.message : "Unable to start FMS flow.");
    } finally {
      setLaunchBusy(false);
    }
  }

  async function handleStageEvidenceUpload(e: ChangeEvent<HTMLInputElement>, stage: FmsStageInstanceOut) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || !selectedFlow) return;
    const ext = file.name.includes(".") ? `.${file.name.split(".").pop()?.toLowerCase()}` : "";
    if (!ALLOWED_EXTS.has(ext)) {
      setStageError("Allowed evidence types: JPG, JPEG, PNG, WEBP, PDF.");
      return;
    }
    setStageError(null);
    setStageSuccess(null);
    setUploadingFile(true);
    try {
      await apiClient.uploadFmsStageAttachment(selectedFlow.id, stage.id, file);
      const refreshed = await apiClient.getFmsFlow(selectedFlow.id);
      setSelectedFlow(refreshed);
      setStageSuccess(`Uploaded '${file.name}' to Stage #${stage.step_order}.`);
      await loadFlows();
    } catch (err) {
      setStageError(err instanceof ApiError ? err.message : "Evidence upload failed.");
    } finally {
      setUploadingFile(false);
    }
  }

  async function handleAdvanceStage(e: FormEvent, action: "complete" | "skip") {
    e.preventDefault();
    if (!selectedFlow || !activeStage) return;
    setStageBusy(true);
    setStageError(null);
    setStageSuccess(null);
    try {
      const updated = await apiClient.advanceFmsStage(selectedFlow.id, activeStage.id, {
        action,
        form_data: stageFormValues,
        handoff_notes: handoffNotes.trim() || null,
      });
      setSelectedFlow(updated);
      setStageFormValues({});
      setHandoffNotes("");
      setStageSuccess(
        updated.status === "completed"
          ? `Flow ${updated.flow_number} completed!`
          : `Stage #${activeStage.step_order} completed. Advanced to Stage #${updated.current_stage_order}.`
      );
      await loadFlows();
    } catch (err) {
      setStageError(err instanceof ApiError ? err.message : "Unable to advance stage.");
    } finally {
      setStageBusy(false);
    }
  }

  async function handleAssignStageOwner(stageId: string, employeeId: string) {
    if (!selectedFlow) return;
    setStageBusy(true);
    setStageError(null);
    try {
      const updated = await apiClient.assignFmsStage(
        selectedFlow.id,
        stageId,
        employeeId || null
      );
      setSelectedFlow(updated);
      await loadFlows();
    } catch (err) {
      setStageError(err instanceof ApiError ? err.message : "Unable to assign stage owner.");
    } finally {
      setStageBusy(false);
    }
  }

  async function handleToggleHold(nextStatus: FmsFlowStatus) {
    if (!selectedFlow) return;
    setStageBusy(true);
    setStageError(null);
    try {
      const updated = await apiClient.updateFmsFlowStatus(selectedFlow.id, nextStatus);
      setSelectedFlow(updated);
      await loadFlows();
    } catch (err) {
      setStageError(err instanceof ApiError ? err.message : "Unable to update flow status.");
    } finally {
      setStageBusy(false);
    }
  }

  // Template builder helpers
  function addStageRow() {
    setTmplStages((prev) => [
      ...prev,
      {
        step_order: prev.length + 1,
        name: `Stage ${prev.length + 1}`,
        description: "",
        owner_role_code: "employee",
        sla_hours: 24,
        requires_evidence: false,
        form_fields_json: [],
      },
    ]);
  }

  function addFieldToStage(stageIdx: number) {
    setTmplStages((prev) =>
      prev.map((st, idx) => {
        if (idx !== stageIdx) return st;
        const nextIdx = st.form_fields_json.length + 1;
        const newField: FmsFormFieldSchema = {
          key: `field_${stageIdx + 1}_${nextIdx}`,
          label: `Field ${nextIdx}`,
          field_type: "text",
          required: false,
          options: [],
        };
        return { ...st, form_fields_json: [...st.form_fields_json, newField] };
      })
    );
  }

  async function handleCreateTemplate(e: FormEvent) {
    e.preventDefault();
    setTmplBusy(true);
    setTmplError(null);
    try {
      await apiClient.createFmsTemplate({
        code: tmplCode.trim(),
        name: tmplName.trim(),
        category: tmplCategory,
        description: tmplDesc.trim() || null,
        branch_id: tmplBranchId || (isSuperAdmin ? null : branches[0]?.id || null),
        is_active: true,
        stages: tmplStages.map((s, idx) => ({ ...s, step_order: idx + 1 })),
      });
      setTmplOpen(false);
      setTmplCode("");
      setTmplName("");
      setTmplDesc("");
      await loadMetadata();
    } catch (err) {
      setTmplError(err instanceof ApiError ? err.message : "Failed to create FMS template.");
    } finally {
      setTmplBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Workflow}
        title="FMS & Stage Forms"
        subtitle="Track multi-stage operational workflows across repairs, hallmarking, bridal orders, and branch stock transfers."
        action={
          <div className="flex flex-wrap gap-2">
            {canBuildTemplates && tab === "templates" && (
              <button
                type="button"
                onClick={() => {
                  setTmplError(null);
                  setTmplOpen(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#477A65] bg-white px-3.5 py-2 text-xs font-medium text-[#477A65] hover:bg-[#477A65]/5"
              >
                <Plus className="h-4 w-4" />
                New Flow Template
              </button>
            )}
            {canLaunchFlow && (
              <button
                type="button"
                onClick={() => {
                  setLaunchError(null);
                  setLaunchOpen(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#477A65] px-4 py-2 text-xs font-medium text-white hover:bg-[#3b6755]"
              >
                <Plus className="h-4 w-4" />
                Start New Flow
              </button>
            )}
          </div>
        }
      />

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-[#E8ECE9] pb-3">
        <button
          type="button"
          onClick={() => setTab("flows")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors ${
            tab === "flows"
              ? "bg-[#477A65] text-white"
              : "bg-white text-[#252B28] border border-[#E8ECE9] hover:bg-[#F7F8F6]"
          }`}
        >
          <Workflow className="h-3.5 w-3.5" />
          Active & Historical Flows ({totalFlows})
        </button>
        <button
          type="button"
          onClick={() => setTab("templates")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors ${
            tab === "templates"
              ? "bg-[#477A65] text-white"
              : "bg-white text-[#252B28] border border-[#E8ECE9] hover:bg-[#F7F8F6]"
          }`}
        >
          <Layers className="h-3.5 w-3.5" />
          Flow Templates & Form Schemas ({templates.length})
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {tab === "flows" && (
        <>
          {/* Filters */}
          <div className="grid gap-3 rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs sm:grid-cols-2 lg:grid-cols-4">
            <div className="relative">
              <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-[#858D88]" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search FMS #, title, job ref..."
                className="w-full rounded-lg border border-[#E8ECE9] py-2 pr-3 pl-9 text-xs focus:border-[#477A65] focus:outline-none"
              />
            </div>

            <select
              aria-label="Filter by workflow category"
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value as FmsFlowCategory | "");
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
            >
              <option value="">All Workflow Types</option>
              {(Object.keys(CATEGORY_LABELS) as FmsFlowCategory[]).map((cat) => (
                <option key={cat} value={cat}>
                  {CATEGORY_LABELS[cat]}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by branch"
              value={branchFilter}
              onChange={(e) => {
                setBranchFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
            >
              <option value="">All Branches</option>
              {branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value as FmsFlowStatus | "");
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
            >
              <option value="">All Statuses</option>
              <option value="in_progress">In Progress</option>
              <option value="completed">Completed</option>
              <option value="on_hold">On Hold</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>

          {/* Flows Table */}
          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-[#E8ECE9] text-left text-xs">
                <thead className="bg-[#F7F8F6] text-[11px] font-semibold tracking-wider text-[#858D88] uppercase">
                  <tr>
                    <th className="px-4 py-3">Flow & Title</th>
                    <th className="px-4 py-3">Workflow Type</th>
                    <th className="px-4 py-3">Branch / Party</th>
                    <th className="px-4 py-3">Current Stage & SLA</th>
                    <th className="px-4 py-3">Progress</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8ECE9]">
                  {loading ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-8 text-center text-[#858D88]">
                        Loading flows...
                      </td>
                    </tr>
                  ) : flows.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-10 text-center text-[#858D88]">
                        No FMS flows found. Start a new Repair, Hallmarking, Bridal Order, or Stock Transfer flow.
                      </td>
                    </tr>
                  ) : (
                    flows.map((flow) => {
                      const curr = flow.stages.find(
                        (s) => s.step_order === flow.current_stage_order
                      );
                      return (
                        <tr key={flow.id} className="hover:bg-[#F7F8F6]/60">
                          <td className="px-4 py-3">
                            <p className="font-semibold text-[#252B28]">{flow.title}</p>
                            <p className="text-[11px] text-[#858D88]">
                              {flow.flow_number}
                              {flow.reference_code ? ` • Ref: ${flow.reference_code}` : ""}
                            </p>
                          </td>
                          <td className="px-4 py-3">
                            <p className="font-medium text-[#252B28]">{flow.template.name}</p>
                            <PriorityBadge priority={flow.priority} />
                          </td>
                          <td className="px-4 py-3">
                            <p className="font-medium text-[#252B28]">{flow.branch.name}</p>
                            {flow.customer_or_vendor && (
                              <p className="text-[11px] text-[#858D88]">{flow.customer_or_vendor}</p>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            {curr ? (
                              <div>
                                <p className="font-medium text-[#252B28]">
                                  #{curr.step_order}: {curr.name}
                                </p>
                                <p
                                  className={`text-[11px] ${
                                    curr.is_overdue ? "font-semibold text-red-600" : "text-[#858D88]"
                                  }`}
                                >
                                  {curr.is_overdue ? "SLA Overdue" : `SLA ${curr.sla_hours}h`}
                                  {curr.due_at
                                    ? ` • Due ${new Date(curr.due_at).toLocaleString()}`
                                    : ""}
                                </p>
                              </div>
                            ) : (
                              <span className="text-[#858D88]">All stages finalized</span>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <div className="w-28">
                              <div className="flex justify-between text-[11px] font-medium text-[#252B28]">
                                <span>
                                  {flow.completed_stages_count}/{flow.total_stages_count}
                                </span>
                                <span>{flow.progress_percent}%</span>
                              </div>
                              <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-[#E8ECE9]">
                                <div
                                  className="h-full bg-[#477A65]"
                                  style={{ width: `${flow.progress_percent}%` }}
                                />
                              </div>
                            </div>
                          </td>
                          <td className="px-4 py-3">
                            <span
                              className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-medium capitalize ${
                                FLOW_STATUS_STYLES[flow.status]
                              }`}
                            >
                              {flow.status.replace(/_/g, " ")}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-right">
                            <button
                              type="button"
                              onClick={() => openFlowModal(flow)}
                              className="inline-flex items-center gap-1 rounded-lg bg-[#477A65] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#3b6755]"
                            >
                              Open Flow
                              <ArrowRight className="h-3.5 w-3.5" />
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              pageSize={12}
              total={totalFlows}
              totalPages={totalPages}
              onPageChange={setPage}
            />
          </div>
        </>
      )}

      {tab === "templates" && (
        <div className="grid gap-4 md:grid-cols-2">
          {templates.map((tmpl) => (
            <div
              key={tmpl.id}
              className="flex flex-col justify-between rounded-xl border border-[#E8ECE9] bg-white p-5 shadow-xs"
            >
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="rounded bg-[#477A65]/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#477A65]">
                    {tmpl.code}
                  </span>
                  <span className="text-[11px] font-medium text-[#C5A45B] uppercase">
                    {CATEGORY_LABELS[tmpl.category]}
                  </span>
                </div>
                <h3 className="mt-2 text-sm font-semibold text-[#252B28]">{tmpl.name}</h3>
                {tmpl.description && (
                  <p className="mt-1 text-xs text-[#858D88]">{tmpl.description}</p>
                )}

                <ol className="mt-4 space-y-2 border-t border-[#E8ECE9] pt-3 text-xs">
                  {tmpl.stages.map((st) => (
                    <li
                      key={st.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[#F7F8F6] px-3 py-2"
                    >
                      <div>
                        <p className="font-medium text-[#252B28]">
                          {st.step_order}. {st.name}
                        </p>
                        <p className="text-[11px] text-[#858D88]">
                          {st.owner_role_code ? ROLE_LABELS[st.owner_role_code] : "Any Role"} • SLA{" "}
                          {st.sla_hours}h • {st.form_fields_json.length} form field
                          {st.form_fields_json.length === 1 ? "" : "s"}
                          {st.requires_evidence ? " • Evidence Required" : ""}
                        </p>
                      </div>
                    </li>
                  ))}
                </ol>
              </div>
              {canLaunchFlow && (
                <div className="mt-4 flex justify-end border-t border-[#E8ECE9] pt-3">
                  <button
                    type="button"
                    onClick={() => {
                      setLaunchTemplateId(tmpl.id);
                      setLaunchOpen(true);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg bg-[#477A65] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#3b6755]"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Launch Flow
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Active Flow Execution & Sequential Stage Forms Modal */}
      <Modal
        open={Boolean(selectedFlow)}
        onClose={() => setSelectedFlow(null)}
        title={selectedFlow ? `${selectedFlow.flow_number}: ${selectedFlow.title}` : "Flow Details"}
        subtitle={
          selectedFlow
            ? `${selectedFlow.template.name} • ${selectedFlow.branch.name}${
                selectedFlow.customer_or_vendor ? ` • ${selectedFlow.customer_or_vendor}` : ""
              }`
            : undefined
        }
        maxWidthClass="max-w-4xl"
      >
        {selectedFlow && (
          <div className="space-y-5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E8ECE9] bg-[#F7F8F6] px-4 py-3">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`rounded-full px-2.5 py-0.5 font-medium capitalize ${
                    FLOW_STATUS_STYLES[selectedFlow.status]
                  }`}
                >
                  {selectedFlow.status.replace(/_/g, " ")}
                </span>
                <PriorityBadge priority={selectedFlow.priority} />
                {selectedFlow.reference_code && (
                  <span className="rounded bg-white px-2 py-0.5 text-[11px] font-medium text-[#252B28]">
                    Ref: {selectedFlow.reference_code}
                  </span>
                )}
              </div>
              {canLaunchFlow && selectedFlow.status !== "completed" && (
                <div className="flex gap-2">
                  {selectedFlow.status === "in_progress" ? (
                    <button
                      type="button"
                      disabled={stageBusy}
                      onClick={() => void handleToggleHold("on_hold")}
                      className="rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-[11px] font-medium text-amber-800 hover:bg-amber-50"
                    >
                      Put On Hold
                    </button>
                  ) : selectedFlow.status === "on_hold" ? (
                    <button
                      type="button"
                      disabled={stageBusy}
                      onClick={() => void handleToggleHold("in_progress")}
                      className="rounded-lg border border-[#477A65] bg-white px-2.5 py-1 text-[11px] font-medium text-[#477A65]"
                    >
                      Resume Flow
                    </button>
                  ) : null}
                </div>
              )}
            </div>

            {stageError && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-red-700">
                {stageError}
              </div>
            )}
            {stageSuccess && (
              <div className="rounded-lg border border-[#477A65]/30 bg-[#477A65]/10 px-3 py-2 text-[#477A65]">
                {stageSuccess}
              </div>
            )}

            {/* Sequential Stages Pipeline */}
            <div className="space-y-3">
              {selectedFlow.stages.map((st) => {
                const isActive =
                  selectedFlow.status === "in_progress" &&
                  selectedFlow.current_stage_order === st.step_order;
                return (
                  <div
                    key={st.id}
                    className={`rounded-xl border p-4 ${
                      isActive
                        ? "border-[#477A65] bg-[#477A65]/5"
                        : st.status === "completed"
                        ? "border-[#E8ECE9] bg-white"
                        : "border-[#E8ECE9] bg-[#F7F8F6]/60"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        {st.status === "completed" ? (
                          <CheckCircle2 className="h-4 w-4 text-[#477A65]" />
                        ) : st.is_overdue ? (
                          <AlertTriangle className="h-4 w-4 text-red-600" />
                        ) : (
                          <Clock className="h-4 w-4 text-[#C5A45B]" />
                        )}
                        <span className="text-sm font-semibold text-[#252B28]">
                          Stage {st.step_order}: {st.name}
                        </span>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-white px-2 py-0.5 text-[11px] text-[#858D88] uppercase">
                          {st.status.replace(/_/g, " ")}
                        </span>
                        {canLaunchFlow && st.status !== "completed" && st.status !== "skipped" && (
                          <select
                            aria-label={`Assign owner for stage ${st.step_order}`}
                            value={st.assigned_employee_id || ""}
                            disabled={stageBusy}
                            onChange={(e) => void handleAssignStageOwner(st.id, e.target.value)}
                            className="rounded-lg border border-[#E8ECE9] bg-white px-2 py-1 text-[11px]"
                          >
                            <option value="">
                              {st.owner_role_code
                                ? `Role: ${ROLE_LABELS[st.owner_role_code]}`
                                : "Unassigned"}
                            </option>
                            {employees
                              .filter((emp) => emp.branch_id === selectedFlow.branch_id)
                              .map((emp) => (
                                <option key={emp.id} value={emp.id}>
                                  {emp.full_name} ({emp.employee_code})
                                </option>
                              ))}
                          </select>
                        )}
                      </div>
                    </div>

                    {st.description && <p className="mt-1 text-[#858D88]">{st.description}</p>}

                    {/* Completed Form Summary */}
                    {st.status === "completed" && (
                      <div className="mt-3 space-y-2 border-t border-[#E8ECE9] pt-2.5">
                        {Object.keys(st.form_data_json).length > 0 && (
                          <div className="grid gap-2 rounded-lg bg-[#F7F8F6] p-2.5 sm:grid-cols-2">
                            {Object.entries(st.form_data_json).map(([k, val]) => (
                              <div key={k}>
                                <span className="text-[10px] text-[#858D88] uppercase">{k}: </span>
                                <span className="font-medium text-[#252B28]">{String(val)}</span>
                              </div>
                            ))}
                          </div>
                        )}
                        {st.handoff_notes && (
                          <p className="text-[#252B28]">
                            <strong>Handoff Notes:</strong> {st.handoff_notes}
                          </p>
                        )}
                        {st.attachments.length > 0 && (
                          <EvidenceAttachmentList
                            attachments={st.attachments}
                            fetchBlob={(id, dl) => apiClient.fetchFmsAttachmentBlob(id, dl)}
                          />
                        )}
                      </div>
                    )}

                    {/* Active Stage Execution Form + Evidence Upload */}
                    {isActive && (
                      <form
                        onSubmit={(e) => void handleAdvanceStage(e, "complete")}
                        className="mt-4 space-y-3 border-t border-[#477A65]/20 pt-3"
                      >
                        {st.form_schema_json.length > 0 && (
                          <div className="grid gap-3 sm:grid-cols-2">
                            {st.form_schema_json.map((fld) => {
                              const value = stageFormValues[fld.key];
                              if (fld.field_type === "checkbox") {
                                return (
                                  <label
                                    key={fld.key}
                                    className="flex items-center gap-2 rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 sm:col-span-2"
                                  >
                                    <input
                                      type="checkbox"
                                      required={fld.required}
                                      checked={Boolean(value)}
                                      onChange={(e) =>
                                        setStageFormValues((prev) => ({
                                          ...prev,
                                          [fld.key]: e.target.checked,
                                        }))
                                      }
                                    />
                                    <span className="font-medium text-[#252B28]">
                                      {fld.label}
                                      {fld.required ? " *" : ""}
                                    </span>
                                  </label>
                                );
                              }
                              if (fld.field_type === "dropdown") {
                                return (
                                  <div key={fld.key}>
                                    <label className="mb-1 block font-medium text-[#252B28]">
                                      {fld.label}
                                      {fld.required ? " *" : ""}
                                    </label>
                                    <select
                                      required={fld.required}
                                      value={String(value ?? "")}
                                      onChange={(e) =>
                                        setStageFormValues((prev) => ({
                                          ...prev,
                                          [fld.key]: e.target.value,
                                        }))
                                      }
                                      className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
                                    >
                                      <option value="">Select...</option>
                                      {(fld.options || []).map((opt) => (
                                        <option key={opt} value={opt}>
                                          {opt}
                                        </option>
                                      ))}
                                    </select>
                                  </div>
                                );
                              }
                              if (fld.field_type === "file") {
                                return (
                                  <div key={fld.key} className="sm:col-span-2">
                                    <p className="font-medium text-[#252B28]">
                                      {fld.label} {fld.required ? "*" : ""} — Upload in Evidence section below
                                    </p>
                                  </div>
                                );
                              }
                              return (
                                <div key={fld.key}>
                                  <label className="mb-1 block font-medium text-[#252B28]">
                                    {fld.label}
                                    {fld.required ? " *" : ""}
                                  </label>
                                  <input
                                    type={fld.field_type === "number" ? "number" : fld.field_type === "date" ? "date" : "text"}
                                    step={fld.field_type === "number" ? "any" : undefined}
                                    required={fld.required}
                                    value={String(value ?? "")}
                                    onChange={(e) =>
                                      setStageFormValues((prev) => ({
                                        ...prev,
                                        [fld.key]: e.target.value,
                                      }))
                                    }
                                    className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
                                  />
                                </div>
                              );
                            })}
                          </div>
                        )}

                        {/* Stage Evidence Upload */}
                        <div className="space-y-2 rounded-lg border border-[#E8ECE9] bg-white p-3">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="flex items-center gap-1.5 font-semibold text-[#252B28]">
                              <Paperclip className="h-3.5 w-3.5 text-[#477A65]" />
                              Stage Evidence ({st.attachments.length})
                              {st.requires_evidence && (
                                <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                                  Required
                                </span>
                              )}
                            </span>
                            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#477A65] px-2.5 py-1 text-[11px] font-medium text-[#477A65] hover:bg-[#477A65]/5">
                              <Upload className="h-3 w-3" />
                              {uploadingFile ? "Uploading..." : "Upload File"}
                              <input
                                type="file"
                                accept=".jpg,.jpeg,.png,.webp,.pdf"
                                disabled={uploadingFile || stageBusy}
                                onChange={(e) => void handleStageEvidenceUpload(e, st)}
                                className="hidden"
                              />
                            </label>
                          </div>
                          <EvidenceAttachmentList
                            attachments={st.attachments}
                            emptyText="No evidence attached to this stage yet."
                            fetchBlob={(id, dl) => apiClient.fetchFmsAttachmentBlob(id, dl)}
                          />
                        </div>

                        <textarea
                          rows={2}
                          value={handoffNotes}
                          onChange={(e) => setHandoffNotes(e.target.value)}
                          placeholder="Handoff remarks for next stage owner..."
                          className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
                        />

                        <div className="flex flex-wrap justify-end gap-2">
                          {canLaunchFlow && (
                            <button
                              type="button"
                              disabled={stageBusy}
                              onClick={(e) => void handleAdvanceStage(e, "skip")}
                              className="inline-flex items-center gap-1 rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs font-medium text-[#858D88] hover:bg-[#F7F8F6]"
                            >
                              <SkipForward className="h-3.5 w-3.5" />
                              Skip Stage
                            </button>
                          )}
                          <button
                            type="submit"
                            disabled={stageBusy}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-[#477A65] px-4 py-2 text-xs font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Complete Stage & Advance
                          </button>
                        </div>
                      </form>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </Modal>

      {/* Start New Flow Modal */}
      <Modal
        open={launchOpen}
        onClose={() => setLaunchOpen(false)}
        title="Launch New FMS Flow"
        subtitle="Select a workflow blueprint and initialize sequential stages."
        maxWidthClass="max-w-lg"
      >
        <form onSubmit={(e) => void handleLaunchSubmit(e)} className="space-y-3 text-xs">
          {launchError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-red-700">
              {launchError}
            </div>
          )}

          <div>
            <label className="mb-1 block font-medium text-[#252B28]">Workflow Template *</label>
            <select
              required
              value={launchTemplateId}
              onChange={(e) => setLaunchTemplateId(e.target.value)}
              className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2"
            >
              {templates
                .filter((t) => t.is_active)
                .map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.code})
                  </option>
                ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block font-medium text-[#252B28]">Flow Title *</label>
            <input
              type="text"
              required
              value={launchTitle}
              onChange={(e) => setLaunchTitle(e.target.value)}
              placeholder="e.g. Kundan Bridal Set Custom Sizing - Mrs. Shah"
              className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block font-medium text-[#252B28]">Job Card / Voucher #</label>
              <input
                type="text"
                value={launchRef}
                onChange={(e) => setLaunchRef(e.target.value)}
                placeholder="JOB-2026-001"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
              />
            </div>
            <div>
              <label className="mb-1 block font-medium text-[#252B28]">Customer / Vendor</label>
              <input
                type="text"
                value={launchParty}
                onChange={(e) => setLaunchParty(e.target.value)}
                placeholder="Customer or karigar name"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
              />
            </div>
            <div>
              <label className="mb-1 block font-medium text-[#252B28]">Branch *</label>
              <select
                required
                value={launchBranchId}
                onChange={(e) => setLaunchBranchId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2"
              >
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block font-medium text-[#252B28]">Department</label>
              <select
                value={launchDeptId}
                onChange={(e) => setLaunchDeptId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2"
              >
                <option value="">All / Optional</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block font-medium text-[#252B28]">Priority</label>
            <select
              value={launchPriority}
              onChange={(e) => setLaunchPriority(e.target.value as TaskPriority)}
              className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </div>

          <textarea
            rows={2}
            value={launchNotes}
            onChange={(e) => setLaunchNotes(e.target.value)}
            placeholder="Special handling instructions..."
            className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
          />

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setLaunchOpen(false)}
              className="rounded-lg border border-[#E8ECE9] px-3 py-2 text-[#252B28]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={launchBusy}
              className="rounded-lg bg-[#477A65] px-4 py-2 font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {launchBusy ? "Starting..." : "Start Flow"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Create Flow Template & Stage Forms Builder Modal */}
      <Modal
        open={tmplOpen}
        onClose={() => setTmplOpen(false)}
        title="Create FMS Flow Template"
        subtitle="Define sequential workflow stages, owners, SLAs, and configurable stage form fields."
        maxWidthClass="max-w-3xl"
      >
        <form onSubmit={(e) => void handleCreateTemplate(e)} className="space-y-4 text-xs">
          {tmplError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-red-700">
              {tmplError}
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block font-medium text-[#252B28]">Template Code *</label>
              <input
                type="text"
                required
                value={tmplCode}
                onChange={(e) => setTmplCode(e.target.value)}
                placeholder="GOLD-BUYBACK"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block font-medium text-[#252B28]">Template Name *</label>
              <input
                type="text"
                required
                value={tmplName}
                onChange={(e) => setTmplName(e.target.value)}
                placeholder="Old Gold Exchange & Melting"
                className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
              />
            </div>
            <div>
              <label className="mb-1 block font-medium text-[#252B28]">Category</label>
              <select
                value={tmplCategory}
                onChange={(e) => setTmplCategory(e.target.value as FmsFlowCategory)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2"
              >
                {(Object.keys(CATEGORY_LABELS) as FmsFlowCategory[]).map((cat) => (
                  <option key={cat} value={cat}>
                    {CATEGORY_LABELS[cat]}
                  </option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block font-medium text-[#252B28]">Branch Scope</label>
              <select
                value={tmplBranchId}
                onChange={(e) => setTmplBranchId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-white px-3 py-2"
              >
                {isSuperAdmin && <option value="">Global (All Branches)</option>}
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <input
            type="text"
            value={tmplDesc}
            onChange={(e) => setTmplDesc(e.target.value)}
            placeholder="Template description..."
            className="w-full rounded-lg border border-[#E8ECE9] px-3 py-2"
          />

          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-[#252B28] uppercase">
                Sequential Stages ({tmplStages.length})
              </span>
              <button
                type="button"
                onClick={addStageRow}
                className="inline-flex items-center gap-1 rounded border border-[#477A65] px-2.5 py-1 font-medium text-[#477A65]"
              >
                <Plus className="h-3 w-3" />
                Add Stage
              </button>
            </div>

            {tmplStages.map((st, sIdx) => (
              <div key={sIdx} className="space-y-2.5 rounded-xl border border-[#E8ECE9] bg-[#F7F8F6] p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-[#477A65]">#{sIdx + 1}</span>
                  <input
                    type="text"
                    required
                    value={st.name}
                    onChange={(e) =>
                      setTmplStages((prev) =>
                        prev.map((item, i) => (i === sIdx ? { ...item, name: e.target.value } : item))
                      )
                    }
                    placeholder="Stage name"
                    className="flex-1 rounded border border-[#E8ECE9] bg-white px-2.5 py-1.5"
                  />
                  <select
                    value={st.owner_role_code || "employee"}
                    onChange={(e) =>
                      setTmplStages((prev) =>
                        prev.map((item, i) =>
                          i === sIdx
                            ? { ...item, owner_role_code: e.target.value as RoleCode }
                            : item
                        )
                      )
                    }
                    className="rounded border border-[#E8ECE9] bg-white px-2 py-1.5"
                  >
                    {(Object.keys(ROLE_LABELS) as RoleCode[]).map((rc) => (
                      <option key={rc} value={rc}>
                        {ROLE_LABELS[rc]}
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={1}
                    value={st.sla_hours}
                    onChange={(e) =>
                      setTmplStages((prev) =>
                        prev.map((item, i) =>
                          i === sIdx ? { ...item, sla_hours: Number(e.target.value) || 24 } : item
                        )
                      )
                    }
                    className="w-20 rounded border border-[#E8ECE9] bg-white px-2 py-1.5"
                    title="SLA Hours"
                  />
                  <label className="flex items-center gap-1">
                    <input
                      type="checkbox"
                      checked={st.requires_evidence}
                      onChange={(e) =>
                        setTmplStages((prev) =>
                          prev.map((item, i) =>
                            i === sIdx ? { ...item, requires_evidence: e.target.checked } : item
                          )
                        )
                      }
                    />
                    Evidence
                  </label>
                  {tmplStages.length > 1 && (
                    <button
                      type="button"
                      onClick={() =>
                        setTmplStages((prev) => prev.filter((_, i) => i !== sIdx))
                      }
                      className="text-red-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </div>

                {/* Form Fields inside stage */}
                <div className="space-y-1.5 pl-4">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-medium text-[#858D88]">
                      Stage Form Fields ({st.form_fields_json.length})
                    </span>
                    <button
                      type="button"
                      onClick={() => addFieldToStage(sIdx)}
                      className="text-[11px] font-medium text-[#477A65] hover:underline"
                    >
                      + Add Field
                    </button>
                  </div>
                  {st.form_fields_json.map((fld, fIdx) => (
                    <div key={fIdx} className="flex flex-wrap items-center gap-2">
                      <input
                        type="text"
                        required
                        value={fld.label}
                        onChange={(e) =>
                          setTmplStages((prev) =>
                            prev.map((item, i) =>
                              i === sIdx
                                ? {
                                    ...item,
                                    form_fields_json: item.form_fields_json.map((f, j) =>
                                      j === fIdx
                                        ? {
                                            ...f,
                                            label: e.target.value,
                                            key:
                                              e.target.value
                                                .trim()
                                                .toLowerCase()
                                                .replace(/[^a-z0-9]+/g, "_")
                                                .replace(/^[^a-z]+/, "f_") || `field_${fIdx + 1}`,
                                          }
                                        : f
                                    ),
                                  }
                                : item
                            )
                          )
                        }
                        placeholder="Field label"
                        className="flex-1 rounded border border-[#E8ECE9] bg-white px-2 py-1 text-[11px]"
                      />
                      <select
                        value={fld.field_type}
                        onChange={(e) =>
                          setTmplStages((prev) =>
                            prev.map((item, i) =>
                              i === sIdx
                                ? {
                                    ...item,
                                    form_fields_json: item.form_fields_json.map((f, j) =>
                                      j === fIdx
                                        ? { ...f, field_type: e.target.value as FmsFormFieldType }
                                        : f
                                    ),
                                  }
                                : item
                            )
                          )
                        }
                        className="rounded border border-[#E8ECE9] bg-white px-2 py-1 text-[11px]"
                      >
                        <option value="text">Text</option>
                        <option value="number">Number</option>
                        <option value="date">Date</option>
                        <option value="dropdown">Dropdown</option>
                        <option value="checkbox">Checkbox</option>
                        <option value="file">File</option>
                      </select>
                      {fld.field_type === "dropdown" && (
                        <input
                          type="text"
                          value={(fld.options || []).join(", ")}
                          onChange={(e) =>
                            setTmplStages((prev) =>
                              prev.map((item, i) =>
                                i === sIdx
                                  ? {
                                      ...item,
                                      form_fields_json: item.form_fields_json.map((f, j) =>
                                        j === fIdx
                                          ? {
                                              ...f,
                                              options: e.target.value
                                                .split(",")
                                                .map((x) => x.trim())
                                                .filter(Boolean),
                                            }
                                          : f
                                      ),
                                    }
                                  : item
                              )
                            )
                          }
                          placeholder="Option1, Option2"
                          className="w-36 rounded border border-[#E8ECE9] bg-white px-2 py-1 text-[11px]"
                        />
                      )}
                      <label className="flex items-center gap-1 text-[11px]">
                        <input
                          type="checkbox"
                          checked={fld.required}
                          onChange={(e) =>
                            setTmplStages((prev) =>
                              prev.map((item, i) =>
                                i === sIdx
                                  ? {
                                      ...item,
                                      form_fields_json: item.form_fields_json.map((f, j) =>
                                        j === fIdx ? { ...f, required: e.target.checked } : f
                                      ),
                                    }
                                  : item
                              )
                            )
                          }
                        />
                        Req
                      </label>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setTmplOpen(false)}
              className="rounded-lg border border-[#E8ECE9] px-3 py-2"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={tmplBusy}
              className="rounded-lg bg-[#477A65] px-4 py-2 font-medium text-white hover:bg-[#3b6755] disabled:opacity-60"
            >
              {tmplBusy ? "Saving..." : "Save Template"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
