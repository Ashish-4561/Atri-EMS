import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { apiClient, tokenStorage } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import type { UserOut } from "./types/auth";
import type { FmsFlowInstanceOut, FmsFlowTemplateOut } from "./types/fms";

const MANAGER_USER: UserOut = {
  id: "u-bm",
  email: "bm@dhanrajjewellers.com",
  full_name: "Rohan Kulkarni",
  is_active: true,
  last_login_at: null,
  created_at: "2026-12-01T10:00:00Z",
  role: {
    id: "r-3",
    code: "branch_manager",
    name: "Branch Manager",
    description: "Branch Manager",
    hierarchy_level: 60,
  },
};

const REPAIR_TEMPLATE: FmsFlowTemplateOut = {
  id: "tmpl-1",
  code: "REPAIR-FLOW",
  name: "Customer Repair & Alteration Flow",
  category: "repair",
  description: "Repair workflow from intake to handoff.",
  branch_id: null,
  branch: null,
  is_active: true,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  stages: [
    {
      id: "st-tmpl-1",
      template_id: "tmpl-1",
      step_order: 1,
      name: "Intake & Weight Inspection",
      description: "Log item weight and upload photo.",
      owner_role_code: "employee",
      department_id: null,
      department: null,
      sla_hours: 4,
      requires_evidence: false,
      form_fields_json: [
        {
          key: "item_description",
          label: "Ornament Description",
          field_type: "text",
          required: true,
        },
        {
          key: "gross_weight_gm",
          label: "Incoming Gross Weight (g)",
          field_type: "number",
          required: true,
        },
      ],
    },
    {
      id: "st-tmpl-2",
      template_id: "tmpl-1",
      step_order: 2,
      name: "Customer Handoff",
      description: "Final delivery.",
      owner_role_code: "employee",
      department_id: null,
      department: null,
      sla_hours: 24,
      requires_evidence: false,
      form_fields_json: [],
    },
  ],
};

const ACTIVE_FLOW: FmsFlowInstanceOut = {
  id: "flow-1",
  flow_number: "FMS-A1B2C3D4",
  template_id: "tmpl-1",
  template: {
    id: "tmpl-1",
    code: "REPAIR-FLOW",
    name: "Customer Repair & Alteration Flow",
    category: "repair",
  },
  title: "Kundan Necklace Clasp Repair - Mrs. Mehta",
  reference_code: "JOB-901",
  customer_or_vendor: "Mrs. Mehta",
  notes: null,
  priority: "high",
  branch_id: "b-1",
  branch: { id: "b-1", code: "MUM-HO", name: "Mumbai HO", is_active: true },
  department_id: "d-1",
  department: { id: "d-1", code: "REPAIR", name: "Repair", is_active: true },
  current_stage_order: 1,
  status: "in_progress",
  started_at: "2026-12-03T08:00:00Z",
  completed_at: null,
  created_at: "2026-12-03T08:00:00Z",
  updated_at: "2026-12-03T08:00:00Z",
  total_stages_count: 2,
  completed_stages_count: 0,
  progress_percent: 0,
  attachments: [],
  stages: [
    {
      id: "stage-1",
      flow_instance_id: "flow-1",
      stage_template_id: "st-tmpl-1",
      step_order: 1,
      name: "Intake & Weight Inspection",
      description: "Log item weight and upload photo.",
      owner_role_code: "employee",
      department_id: "d-1",
      department: { id: "d-1", code: "REPAIR", name: "Repair", is_active: true },
      assigned_employee_id: null,
      assigned_employee: null,
      sla_hours: 4,
      due_at: "2026-12-03T12:00:00Z",
      status: "in_progress",
      requires_evidence: false,
      form_schema_json: REPAIR_TEMPLATE.stages[0].form_fields_json,
      form_data_json: {},
      handoff_notes: null,
      started_at: "2026-12-03T08:00:00Z",
      completed_at: null,
      completed_by_user_id: null,
      completed_by_user: null,
      attachments: [],
      is_overdue: false,
    },
    {
      id: "stage-2",
      flow_instance_id: "flow-1",
      stage_template_id: "st-tmpl-2",
      step_order: 2,
      name: "Customer Handoff",
      description: "Final delivery.",
      owner_role_code: "employee",
      department_id: "d-1",
      department: { id: "d-1", code: "REPAIR", name: "Repair", is_active: true },
      assigned_employee_id: null,
      assigned_employee: null,
      sla_hours: 24,
      due_at: null,
      status: "pending",
      requires_evidence: false,
      form_schema_json: [],
      form_data_json: {},
      handoff_notes: null,
      started_at: null,
      completed_at: null,
      completed_by_user_id: null,
      completed_by_user: null,
      attachments: [],
      is_overdue: false,
    },
  ],
};

describe("FMS Workflows & Stage Forms UI", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    tokenStorage.setTokens("access", "refresh");
  });

  it("renders FMS flows, opens active stage form, and submits to advance sequentially", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(MANAGER_USER);
    vi.spyOn(apiClient, "listFmsTemplates").mockResolvedValue({
      items: [REPAIR_TEMPLATE],
      total: 1,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "listBranches").mockResolvedValue({
      items: [ACTIVE_FLOW.branch as never],
      total: 1,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "listDepartments").mockResolvedValue({
      items: [ACTIVE_FLOW.department as never],
      total: 1,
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
    vi.spyOn(apiClient, "listFmsFlows").mockResolvedValue({
      items: [ACTIVE_FLOW],
      total: 1,
      page: 1,
      page_size: 12,
      total_pages: 1,
    });

    const advanceSpy = vi.spyOn(apiClient, "advanceFmsStage").mockResolvedValue({
      ...ACTIVE_FLOW,
      current_stage_order: 2,
      completed_stages_count: 1,
      progress_percent: 50,
      stages: [
        { ...ACTIVE_FLOW.stages[0], status: "completed" },
        { ...ACTIVE_FLOW.stages[1], status: "in_progress" },
      ],
    });

    const { container } = render(
      <MemoryRouter initialEntries={["/fms"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(
      await screen.findByText("Kundan Necklace Clasp Repair - Mrs. Mehta")
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Open Flow/i }));
    expect(await screen.findByText("Ornament Description *")).toBeInTheDocument();

    const textInputs = container.querySelectorAll('form input[type="text"]');
    const numInputs = container.querySelectorAll('form input[type="number"]');
    await user.type(textInputs[textInputs.length - 1], "22K Kundan Necklace");
    await user.type(numInputs[numInputs.length - 1], "42.5");
    await user.type(
      screen.getByPlaceholderText(/Handoff remarks for next stage owner/i),
      "Checked clasp ring."
    );
    await user.click(screen.getByRole("button", { name: /Complete Stage & Advance/i }));

    expect(advanceSpy).toHaveBeenCalledWith("flow-1", "stage-1", {
      action: "complete",
      form_data: {
        item_description: "22K Kundan Necklace",
        gross_weight_gm: "42.5",
      },
      handoff_notes: "Checked clasp ring.",
    });
    expect(await screen.findByText(/Advanced to Stage #2/i)).toBeInTheDocument();
  });

  it("displays seeded FMS templates and opens template builder modal", async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(MANAGER_USER);
    vi.spyOn(apiClient, "listFmsTemplates").mockResolvedValue({
      items: [REPAIR_TEMPLATE],
      total: 1,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "listBranches").mockResolvedValue({
      items: [ACTIVE_FLOW.branch as never],
      total: 1,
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
    vi.spyOn(apiClient, "listEmployees").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      total_pages: 1,
    });
    vi.spyOn(apiClient, "listFmsFlows").mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 12,
      total_pages: 1,
    });

    render(
      <MemoryRouter initialEntries={["/fms"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    await user.click(await screen.findByRole("button", { name: /Flow Templates & Form Schemas/i }));
    expect(await screen.findByText("REPAIR-FLOW")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /New Flow Template/i }));
    expect(await screen.findByText("Create FMS Flow Template")).toBeInTheDocument();
  });
});
