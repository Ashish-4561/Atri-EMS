import type {
  HealthResponse,
  MessageResponse,
  OrganizationProfileOut,
  RegisterOrganizationPayload,
  RoleCode,
  RoleOut,
  TokenResponse,
  UserOut,
} from "../types/auth";
import type {
  BranchOut,
  BranchPayload,
  DepartmentOut,
  DepartmentPayload,
  DesignationOut,
  DesignationPayload,
  EmployeeOut,
  EmployeePayload,
  ListQueryParams,
  PaginatedResponse,
  UserCreatePayload,
  UserManageOut,
  UserUpdatePayload,
} from "../types/organization";
import type {
  AssignmentType,
  AuditLogOut,
  AuditLogQueryParams,
  ChecklistGeneratePayload,
  ChecklistInstanceOut,
  ChecklistQueryParams,
  ChecklistTemplateItemOut,
  ChecklistTemplateItemPayload,
  ChecklistTemplateOut,
  ChecklistTemplatePayload,
  ExecutionDashboardSummary,
  RecurrenceGenerateResponse,
  RecurrenceRuleOut,
  RecurrenceRulePayload,
  TaskActivityLogOut,
  TaskAttachmentOut,
  TaskOut,
  TaskPayload,
  TaskQueryParams,
  TaskSessionOut,
  TaskSessionPayload,
  TaskStatus,
  VerificationHistoryItemOut,
  VerificationHistoryQueryParams,
  VerificationQueueItemOut,
  VerificationQueueQueryParams,
} from "../types/tasks";

import type {
  FmsFlowInstanceCreatePayload,
  FmsFlowInstanceOut,
  FmsFlowQueryParams,
  FmsFlowStatus,
  FmsFlowTemplateCreatePayload,
  FmsFlowTemplateOut,
  FmsStageAttachmentOut,
} from "../types/fms";
import type {
  BranchPerformanceReportOut,
  ChecklistReportOut,
  DepartmentPerformanceReportOut,
  EmployeePerformanceReportOut,
  FmsReportOut,
  MisOverviewReportOut,
  ReportExportFormat,
  ReportFilterParams,
  ReportType,
  TaskPerformanceReportOut,
  VerificationReportOut,
} from "../types/reports";
import type {
  AiAdminStatusOut,
  AiAvailabilityOut,
  AiChatPayload,
  AiChatResponse,
  AiConversationDetailOut,
  AiConversationSummaryOut,
  AiPromptSuggestionOut,
} from "../types/ai";
import type {
  AutomationJobOut,
  AutomationJobRunOut,
  EmailDeliveryLogOut,
  EscalationEventOut,
  EscalationRuleOut,
  EscalationTriggerType,
  NotificationOut,
  NotificationPreferenceOut,
  SmtpStatusOut,
} from "../types/automation";

const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") ||
  "http://localhost:8000/api/v1";

const ACCESS_TOKEN_KEY = "dj_access_token";
const REFRESH_TOKEN_KEY = "dj_refresh_token";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export const tokenStorage = {
  getAccessToken: (): string | null => localStorage.getItem(ACCESS_TOKEN_KEY),
  getRefreshToken: (): string | null => localStorage.getItem(REFRESH_TOKEN_KEY),
  setTokens: (accessToken: string, refreshToken: string): void => {
    localStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
    localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
  },
  clear: (): void => {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
  },
};

let refreshPromise: Promise<TokenResponse | null> | null = null;

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0] as { msg?: string };
      return first.msg || "Validation failed.";
    }
  } catch {
    // Ignore JSON parse failures on non-JSON responses.
  }
  return `Request failed with status ${response.status}`;
}

async function tryRefreshTokens(): Promise<TokenResponse | null> {
  if (refreshPromise) {
    return refreshPromise;
  }

  const refreshToken = tokenStorage.getRefreshToken();
  if (!refreshToken) {
    return null;
  }

  refreshPromise = (async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!response.ok) {
        tokenStorage.clear();
        return null;
      }
      const data = (await response.json()) as TokenResponse;
      tokenStorage.setTokens(data.access_token, data.refresh_token);
      return data;
    } catch {
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  { auth = true, retryOn401 = true }: { auth?: boolean; retryOn401?: boolean } = {}
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  if (auth) {
    const token = tokenStorage.getAccessToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 401 && auth && retryOn401) {
    const refreshed = await tryRefreshTokens();
    if (refreshed) {
      return request<T>(path, options, { auth, retryOn401: false });
    }
  }

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(response.status, message);
  }

  return (await response.json()) as T;
}

function buildQuery(params?: object): string {
  if (!params) {
    return "";
  }
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      searchParams.set(key, String(value));
    }
  });
  const qs = searchParams.toString();
  return qs ? `?${qs}` : "";
}

async function fetchAuthenticatedBlob(path: string, retryOn401 = true): Promise<Blob> {
  const headers = new Headers();
  const token = tokenStorage.getAccessToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "GET",
    headers,
  });
  if (response.status === 401 && retryOn401) {
    const refreshed = await tryRefreshTokens();
    if (refreshed) {
      return fetchAuthenticatedBlob(path, false);
    }
  }
  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(response.status, message);
  }
  return response.blob();
}

export const apiClient = {
  getHealth: (): Promise<HealthResponse> =>
    request<HealthResponse>("/health", { method: "GET" }, { auth: false }),

  login: (email: string, password: string): Promise<TokenResponse> =>
    request<TokenResponse>(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      },
      { auth: false }
    ),

  registerOrganization: (payload: RegisterOrganizationPayload): Promise<TokenResponse> =>
    request<TokenResponse>(
      "/auth/register-organization",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      { auth: false }
    ),

  getCurrentOrganization: (): Promise<OrganizationProfileOut> =>
    request<OrganizationProfileOut>("/organization/current", { method: "GET" }),

  updateCurrentOrganization: (payload: {
    name?: string;
    owner_name?: string;
    phone_number?: string;
  }): Promise<OrganizationProfileOut> =>
    request<OrganizationProfileOut>("/organization/current", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  logout: (refreshToken: string): Promise<MessageResponse> =>
    request<MessageResponse>(
      "/auth/logout",
      {
        method: "POST",
        body: JSON.stringify({ refresh_token: refreshToken }),
      },
      { auth: false }
    ),

  getCurrentUser: (): Promise<UserOut> => request<UserOut>("/auth/me", { method: "GET" }),

  changePassword: (currentPassword: string, newPassword: string): Promise<MessageResponse> =>
    request<MessageResponse>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    }),

  listRoles: (): Promise<RoleOut[]> => request<RoleOut[]>("/roles", { method: "GET" }),

  // Branches
  listBranches: (params?: ListQueryParams): Promise<PaginatedResponse<BranchOut>> =>
    request<PaginatedResponse<BranchOut>>(`/branches${buildQuery(params)}`),
  getBranch: (id: string): Promise<BranchOut> => request<BranchOut>(`/branches/${id}`),
  createBranch: (payload: BranchPayload): Promise<BranchOut> =>
    request<BranchOut>("/branches", { method: "POST", body: JSON.stringify(payload) }),
  updateBranch: (id: string, payload: Partial<BranchPayload>): Promise<BranchOut> =>
    request<BranchOut>(`/branches/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  // Departments
  listDepartments: (params?: ListQueryParams): Promise<PaginatedResponse<DepartmentOut>> =>
    request<PaginatedResponse<DepartmentOut>>(`/departments${buildQuery(params)}`),
  getDepartment: (id: string): Promise<DepartmentOut> =>
    request<DepartmentOut>(`/departments/${id}`),
  createDepartment: (payload: DepartmentPayload): Promise<DepartmentOut> =>
    request<DepartmentOut>("/departments", { method: "POST", body: JSON.stringify(payload) }),
  updateDepartment: (id: string, payload: Partial<DepartmentPayload>): Promise<DepartmentOut> =>
    request<DepartmentOut>(`/departments/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  // Designations
  listDesignations: (params?: ListQueryParams): Promise<PaginatedResponse<DesignationOut>> =>
    request<PaginatedResponse<DesignationOut>>(`/designations${buildQuery(params)}`),
  getDesignation: (id: string): Promise<DesignationOut> =>
    request<DesignationOut>(`/designations/${id}`),
  createDesignation: (payload: DesignationPayload): Promise<DesignationOut> =>
    request<DesignationOut>("/designations", { method: "POST", body: JSON.stringify(payload) }),
  updateDesignation: (
    id: string,
    payload: Partial<DesignationPayload>
  ): Promise<DesignationOut> =>
    request<DesignationOut>(`/designations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Employees
  listEmployees: (params?: ListQueryParams): Promise<PaginatedResponse<EmployeeOut>> =>
    request<PaginatedResponse<EmployeeOut>>(`/employees${buildQuery(params)}`),
  getEmployee: (id: string): Promise<EmployeeOut> => request<EmployeeOut>(`/employees/${id}`),
  createEmployee: (payload: EmployeePayload): Promise<EmployeeOut> =>
    request<EmployeeOut>("/employees", { method: "POST", body: JSON.stringify(payload) }),
  updateEmployee: (id: string, payload: Partial<EmployeePayload>): Promise<EmployeeOut> =>
    request<EmployeeOut>(`/employees/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  createEmployeeAccount: (
    id: string,
    payload: { password: string; role_code: RoleCode; branch_ids?: string[] }
  ): Promise<EmployeeOut> =>
    request<EmployeeOut>(`/employees/${id}/create-account`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Users
  listUsers: (params?: ListQueryParams): Promise<PaginatedResponse<UserManageOut>> =>
    request<PaginatedResponse<UserManageOut>>(`/users${buildQuery(params)}`),
  getUser: (id: string): Promise<UserManageOut> => request<UserManageOut>(`/users/${id}`),
  createUser: (payload: UserCreatePayload): Promise<UserManageOut> =>
    request<UserManageOut>("/users", { method: "POST", body: JSON.stringify(payload) }),
  updateUser: (id: string, payload: UserUpdatePayload): Promise<UserManageOut> =>
    request<UserManageOut>(`/users/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  resetUserPassword: (id: string, newPassword: string): Promise<MessageResponse> =>
    request<MessageResponse>(`/users/${id}/reset-password`, {
      method: "POST",
      body: JSON.stringify({ new_password: newPassword }),
    }),

  // Task Sessions
  listSessions: (isActive?: boolean): Promise<TaskSessionOut[]> =>
    request<TaskSessionOut[]>(
      `/sessions${isActive !== undefined ? `?is_active=${String(isActive)}` : ""}`
    ),
  createSession: (payload: TaskSessionPayload): Promise<TaskSessionOut> =>
    request<TaskSessionOut>("/sessions", { method: "POST", body: JSON.stringify(payload) }),
  updateSession: (id: string, payload: Partial<TaskSessionPayload>): Promise<TaskSessionOut> =>
    request<TaskSessionOut>(`/sessions/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Tasks
  listTasks: (params?: TaskQueryParams): Promise<PaginatedResponse<TaskOut>> =>
    request<PaginatedResponse<TaskOut>>(`/tasks${buildQuery(params)}`),
  getTask: (id: string): Promise<TaskOut> => request<TaskOut>(`/tasks/${id}`),
  createTask: (payload: TaskPayload): Promise<TaskOut> =>
    request<TaskOut>("/tasks", { method: "POST", body: JSON.stringify(payload) }),
  updateTask: (id: string, payload: Partial<TaskPayload>): Promise<TaskOut> =>
    request<TaskOut>(`/tasks/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  updateTaskStatus: (
    id: string,
    payload: { status: TaskStatus; completion_notes?: string | null }
  ): Promise<TaskOut> =>
    request<TaskOut>(`/tasks/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  archiveTask: (id: string, isArchived: boolean): Promise<TaskOut> =>
    request<TaskOut>(`/tasks/${id}/archive`, {
      method: "POST",
      body: JSON.stringify({ is_archived: isArchived }),
    }),
  startTask: (id: string): Promise<TaskOut> =>
    request<TaskOut>(`/tasks/${id}/start`, { method: "POST" }),
  addTaskProgress: (
    id: string,
    progressPercent: number,
    notes: string
  ): Promise<TaskOut> =>
    request<TaskOut>(`/tasks/${id}/progress`, {
      method: "POST",
      body: JSON.stringify({ progress_percent: progressPercent, notes }),
    }),
  submitTask: (id: string, notes?: string | null): Promise<TaskOut> =>
    request<TaskOut>(`/tasks/${id}/submit`, {
      method: "POST",
      body: JSON.stringify({ notes: notes ?? null }),
    }),
  delegateTask: (
    id: string,
    payload: {
      target_employee_id: string;
      reason: string;
      assignment_type?: AssignmentType;
      notes?: string | null;
    }
  ): Promise<TaskOut> =>
    request<TaskOut>(`/tasks/${id}/delegate`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  rejectTask: (id: string, reason: string): Promise<TaskOut> =>
    request<TaskOut>(`/tasks/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  approveTask: (id: string, remarks?: string | null): Promise<TaskOut> =>
    request<TaskOut>(`/tasks/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ remarks: remarks ?? null }),
    }),
  getTaskActivities: (id: string): Promise<TaskActivityLogOut[]> =>
    request<TaskActivityLogOut[]>(`/tasks/${id}/activities`),
  getExecutionDashboard: (): Promise<ExecutionDashboardSummary> =>
    request<ExecutionDashboardSummary>("/dashboard/execution-summary"),

  // Task Recurrence Rules
  listRecurrences: (params?: ListQueryParams): Promise<PaginatedResponse<RecurrenceRuleOut>> =>
    request<PaginatedResponse<RecurrenceRuleOut>>(`/task-recurrences${buildQuery(params)}`),
  createRecurrence: (payload: RecurrenceRulePayload): Promise<RecurrenceRuleOut> =>
    request<RecurrenceRuleOut>("/task-recurrences", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateRecurrence: (
    id: string,
    payload: Partial<RecurrenceRulePayload>
  ): Promise<RecurrenceRuleOut> =>
    request<RecurrenceRuleOut>(`/task-recurrences/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  generateRecurrenceTasks: (
    id: string,
    fromDate: string,
    toDate: string
  ): Promise<RecurrenceGenerateResponse> =>
    request<RecurrenceGenerateResponse>(`/task-recurrences/${id}/generate`, {
      method: "POST",
      body: JSON.stringify({ from_date: fromDate, to_date: toDate }),
    }),

  // Daily Checklists
  listChecklistTemplates: (
    params?: ChecklistQueryParams
  ): Promise<PaginatedResponse<ChecklistTemplateOut>> =>
    request<PaginatedResponse<ChecklistTemplateOut>>(
      `/checklists/templates${buildQuery(params)}`
    ),
  createChecklistTemplate: (payload: ChecklistTemplatePayload): Promise<ChecklistTemplateOut> =>
    request<ChecklistTemplateOut>("/checklists/templates", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateChecklistTemplate: (
    id: string,
    payload: Partial<ChecklistTemplatePayload>
  ): Promise<ChecklistTemplateOut> =>
    request<ChecklistTemplateOut>(`/checklists/templates/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  addChecklistTemplateItem: (
    templateId: string,
    payload: ChecklistTemplateItemPayload
  ): Promise<ChecklistTemplateItemOut> =>
    request<ChecklistTemplateItemOut>(`/checklists/templates/${templateId}/items`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateChecklistTemplateItem: (
    templateId: string,
    itemId: string,
    payload: Partial<ChecklistTemplateItemPayload>
  ): Promise<ChecklistTemplateItemOut> =>
    request<ChecklistTemplateItemOut>(`/checklists/templates/${templateId}/items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listChecklistInstances: (
    params?: ChecklistQueryParams
  ): Promise<PaginatedResponse<ChecklistInstanceOut>> =>
    request<PaginatedResponse<ChecklistInstanceOut>>(
      `/checklists/instances${buildQuery(params)}`
    ),
  getChecklistInstance: (id: string): Promise<ChecklistInstanceOut> =>
    request<ChecklistInstanceOut>(`/checklists/instances/${id}`),
  generateChecklistInstance: (
    payload: ChecklistGeneratePayload
  ): Promise<ChecklistInstanceOut> =>
    request<ChecklistInstanceOut>("/checklists/instances/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  toggleChecklistItem: (
    instanceId: string,
    itemId: string,
    isCompleted: boolean,
    notes?: string | null
  ): Promise<ChecklistInstanceOut> =>
    request<ChecklistInstanceOut>(
      `/checklists/instances/${instanceId}/items/${itemId}`,
      {
        method: "PATCH",
        body: JSON.stringify({ is_completed: isCompleted, notes: notes ?? null }),
      }
    ),

  // Evidence Attachments
  uploadTaskAttachment: (
    taskId: string,
    file: File,
    submissionId?: string | null
  ): Promise<TaskAttachmentOut> => {
    const formData = new FormData();
    formData.append("file", file);
    const qs = submissionId ? `?submission_id=${encodeURIComponent(submissionId)}` : "";
    return request<TaskAttachmentOut>(`/tasks/${taskId}/attachments${qs}`, {
      method: "POST",
      body: formData,
    });
  },
  listTaskAttachments: (taskId: string): Promise<TaskAttachmentOut[]> =>
    request<TaskAttachmentOut[]>(`/tasks/${taskId}/attachments`),
  fetchAttachmentBlob: (attachmentId: string, download = false): Promise<Blob> => {
    const qs = download ? "?download=true" : "";
    return fetchAuthenticatedBlob(`/attachments/${attachmentId}/download${qs}`);
  },

  // Verifications
  listVerificationQueue: (
    params?: VerificationQueueQueryParams
  ): Promise<PaginatedResponse<VerificationQueueItemOut>> =>
    request<PaginatedResponse<VerificationQueueItemOut>>(
      `/verifications/queue${buildQuery(params)}`
    ),
  listVerificationHistory: (
    params?: VerificationHistoryQueryParams
  ): Promise<PaginatedResponse<VerificationHistoryItemOut>> =>
    request<PaginatedResponse<VerificationHistoryItemOut>>(
      `/verifications/history${buildQuery(params)}`
    ),

  // Centralized Audit Logs
  listAuditLogs: (params?: AuditLogQueryParams): Promise<PaginatedResponse<AuditLogOut>> =>
    request<PaginatedResponse<AuditLogOut>>(`/audit-logs${buildQuery(params)}`),
  getAuditLog: (auditId: string): Promise<AuditLogOut> =>
    request<AuditLogOut>(`/audit-logs/${auditId}`),

  // FMS (Flow Management System)
  listFmsTemplates: (params?: {
    search?: string;
    category?: string;
    is_active?: boolean;
    page_size?: number;
  }): Promise<PaginatedResponse<FmsFlowTemplateOut>> =>
    request<PaginatedResponse<FmsFlowTemplateOut>>(`/fms/templates${buildQuery(params)}`),
  createFmsTemplate: (payload: FmsFlowTemplateCreatePayload): Promise<FmsFlowTemplateOut> =>
    request<FmsFlowTemplateOut>("/fms/templates", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateFmsTemplate: (
    id: string,
    payload: Partial<FmsFlowTemplateCreatePayload> & { clear_branch?: boolean }
  ): Promise<FmsFlowTemplateOut> =>
    request<FmsFlowTemplateOut>(`/fms/templates/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listFmsFlows: (params?: FmsFlowQueryParams): Promise<PaginatedResponse<FmsFlowInstanceOut>> =>
    request<PaginatedResponse<FmsFlowInstanceOut>>(`/fms/flows${buildQuery(params)}`),
  getFmsFlow: (id: string): Promise<FmsFlowInstanceOut> =>
    request<FmsFlowInstanceOut>(`/fms/flows/${id}`),
  createFmsFlow: (payload: FmsFlowInstanceCreatePayload): Promise<FmsFlowInstanceOut> =>
    request<FmsFlowInstanceOut>("/fms/flows", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateFmsFlowStatus: (
    id: string,
    status: FmsFlowStatus,
    notes?: string | null
  ): Promise<FmsFlowInstanceOut> =>
    request<FmsFlowInstanceOut>(`/fms/flows/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, notes: notes ?? null }),
    }),
  assignFmsStage: (
    flowId: string,
    stageId: string,
    assignedEmployeeId: string | null
  ): Promise<FmsFlowInstanceOut> =>
    request<FmsFlowInstanceOut>(`/fms/flows/${flowId}/stages/${stageId}/assign`, {
      method: "PATCH",
      body: JSON.stringify({ assigned_employee_id: assignedEmployeeId }),
    }),
  advanceFmsStage: (
    flowId: string,
    stageId: string,
    payload: {
      action?: "complete" | "skip";
      form_data: Record<string, unknown>;
      handoff_notes?: string | null;
    }
  ): Promise<FmsFlowInstanceOut> =>
    request<FmsFlowInstanceOut>(`/fms/flows/${flowId}/stages/${stageId}/advance`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  uploadFmsStageAttachment: (
    flowId: string,
    stageId: string,
    file: File
  ): Promise<FmsStageAttachmentOut> => {
    const formData = new FormData();
    formData.append("file", file);
    return request<FmsStageAttachmentOut>(
      `/fms/flows/${flowId}/stages/${stageId}/attachments`,
      {
        method: "POST",
        body: formData,
      }
    );
  },
  fetchFmsAttachmentBlob: (attachmentId: string, download = false): Promise<Blob> => {
    const qs = download ? "?download=true" : "";
    return fetchAuthenticatedBlob(`/fms/attachments/${attachmentId}/download${qs}`);
  },

  // Reports & MIS (Phase 6)
  getMisOverviewReport: (params?: ReportFilterParams): Promise<MisOverviewReportOut> =>
    request<MisOverviewReportOut>(`/reports/overview${buildQuery(params)}`),
  getTaskReport: (params?: ReportFilterParams): Promise<TaskPerformanceReportOut> =>
    request<TaskPerformanceReportOut>(`/reports/tasks${buildQuery(params)}`),
  getEmployeeReport: (params?: ReportFilterParams): Promise<EmployeePerformanceReportOut> =>
    request<EmployeePerformanceReportOut>(`/reports/employees${buildQuery(params)}`),
  getBranchReport: (params?: ReportFilterParams): Promise<BranchPerformanceReportOut> =>
    request<BranchPerformanceReportOut>(`/reports/branches${buildQuery(params)}`),
  getDepartmentReport: (params?: ReportFilterParams): Promise<DepartmentPerformanceReportOut> =>
    request<DepartmentPerformanceReportOut>(`/reports/departments${buildQuery(params)}`),
  getChecklistReport: (params?: ReportFilterParams): Promise<ChecklistReportOut> =>
    request<ChecklistReportOut>(`/reports/checklists${buildQuery(params)}`),
  getVerificationReport: (params?: ReportFilterParams): Promise<VerificationReportOut> =>
    request<VerificationReportOut>(`/reports/verification${buildQuery(params)}`),
  getFmsReport: (params?: ReportFilterParams): Promise<FmsReportOut> =>
    request<FmsReportOut>(`/reports/fms${buildQuery(params)}`),
  exportReportBlob: (
    reportType: ReportType,
    format: ReportExportFormat,
    params?: ReportFilterParams
  ): Promise<Blob> =>
    fetchAuthenticatedBlob(
      `/reports/export${buildQuery({ ...params, report_type: reportType, format })}`
    ),

  // Notifications & Preferences (Phase 7)
  listNotifications: (params?: {
    category?: string;
    notification_type?: string;
    is_read?: boolean;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<NotificationOut>> =>
    request<PaginatedResponse<NotificationOut>>(`/notifications${buildQuery(params)}`),
  getUnreadNotificationCount: (): Promise<{ unread_count: number }> =>
    request<{ unread_count: number }>("/notifications/unread-count"),
  markNotificationRead: (id: string): Promise<NotificationOut> =>
    request<NotificationOut>(`/notifications/${id}/read`, { method: "POST" }),
  markAllNotificationsRead: (): Promise<{ updated_count: number }> =>
    request<{ updated_count: number }>("/notifications/read-all", { method: "POST" }),
  getNotificationPreferences: (): Promise<NotificationPreferenceOut> =>
    request<NotificationPreferenceOut>("/notifications/preferences"),
  updateNotificationPreferences: (
    payload: Partial<NotificationPreferenceOut>
  ): Promise<NotificationPreferenceOut> =>
    request<NotificationPreferenceOut>("/notifications/preferences", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Automation, Jobs & Escalations (Phase 7)
  listAutomationJobs: (): Promise<AutomationJobOut[]> =>
    request<AutomationJobOut[]>("/automation/jobs"),
  updateAutomationJob: (
    jobKey: string,
    payload: {
      is_enabled?: boolean;
      interval_minutes?: number;
      run_at_time?: string | null;
      clear_run_at_time?: boolean;
      timezone_name?: string;
      config_json?: Record<string, unknown>;
    }
  ): Promise<AutomationJobOut> =>
    request<AutomationJobOut>(`/automation/jobs/${jobKey}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  triggerAutomationJob: (jobKey: string): Promise<AutomationJobRunOut> =>
    request<AutomationJobRunOut>(`/automation/jobs/${jobKey}/run`, { method: "POST" }),
  listAutomationJobRuns: (params?: {
    job_key?: string;
    status?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<AutomationJobRunOut>> =>
    request<PaginatedResponse<AutomationJobRunOut>>(`/automation/runs${buildQuery(params)}`),
  listEscalationRules: (): Promise<EscalationRuleOut[]> =>
    request<EscalationRuleOut[]>("/automation/escalation-rules"),
  createEscalationRule: (payload: {
    code: string;
    name: string;
    trigger_type: EscalationTriggerType;
    delay_hours: number;
    target_role_code?: RoleCode | null;
    branch_id?: string | null;
    department_id?: string | null;
    is_active: boolean;
  }): Promise<EscalationRuleOut> =>
    request<EscalationRuleOut>("/automation/escalation-rules", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateEscalationRule: (
    ruleId: string,
    payload: { delay_hours?: number; is_active?: boolean; name?: string }
  ): Promise<EscalationRuleOut> =>
    request<EscalationRuleOut>(`/automation/escalation-rules/${ruleId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listEscalationEvents: (params?: {
    status?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<EscalationEventOut>> =>
    request<PaginatedResponse<EscalationEventOut>>(`/automation/escalations${buildQuery(params)}`),
  updateEscalationEventStatus: (
    eventId: string,
    status: "acknowledged" | "resolved"
  ): Promise<EscalationEventOut> =>
    request<EscalationEventOut>(`/automation/escalations/${eventId}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  getSmtpStatus: (): Promise<SmtpStatusOut> =>
    request<SmtpStatusOut>("/automation/smtp-status"),
  listEmailLogs: (params?: {
    status?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResponse<EmailDeliveryLogOut>> =>
    request<PaginatedResponse<EmailDeliveryLogOut>>(`/automation/email-logs${buildQuery(params)}`),
  getAiAvailability: (): Promise<AiAvailabilityOut> =>
    request<AiAvailabilityOut>("/ai/availability"),
  listAiPrompts: (): Promise<AiPromptSuggestionOut[]> =>
    request<AiPromptSuggestionOut[]>("/ai/prompts"),
  listAiConversations: (): Promise<AiConversationSummaryOut[]> =>
    request<AiConversationSummaryOut[]>("/ai/conversations"),
  createAiConversation: (title?: string): Promise<AiConversationSummaryOut> =>
    request<AiConversationSummaryOut>("/ai/conversations", {
      method: "POST",
      body: JSON.stringify({ title: title ?? null }),
    }),
  getAiConversation: (conversationId: string): Promise<AiConversationDetailOut> =>
    request<AiConversationDetailOut>(`/ai/conversations/${conversationId}`),
  deleteAiConversation: (conversationId: string): Promise<MessageResponse> =>
    request<MessageResponse>(`/ai/conversations/${conversationId}`, {
      method: "DELETE",
    }),
  sendAiChat: (payload: AiChatPayload): Promise<AiChatResponse> =>
    request<AiChatResponse>("/ai/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getAiAdminStatus: (): Promise<AiAdminStatusOut> =>
    request<AiAdminStatusOut>("/ai/admin/status"),
  testAiConnection: (): Promise<AiAdminStatusOut> =>
    request<AiAdminStatusOut>("/ai/admin/test-connection", {
      method: "POST",
    }),
};
