import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { ApiError, apiClient, tokenStorage } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import type { UserOut } from "./types/auth";

const ADMIN_USER: UserOut = {
  id: "u-admin",
  email: "admin@dhanrajjewellers.com",
  full_name: "Super Admin",
  is_active: true,
  last_login_at: null,
  role: {
    id: "r-admin",
    code: "super_admin",
    name: "Super Admin",
    description: null,
    hierarchy_level: 100,
  },
  created_at: "2026-12-01T10:00:00Z",
};

const EMPLOYEE_USER: UserOut = {
  id: "u-emp",
  email: "ananya@dhanrajjewellers.com",
  full_name: "Ananya Joshi",
  is_active: true,
  last_login_at: null,
  role: {
    id: "r-emp",
    code: "employee",
    name: "Employee",
    description: null,
    hierarchy_level: 10,
  },
  created_at: "2026-12-01T10:00:00Z",
};

describe("Phase 8 AI Assistant & Ollama Settings UI", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    tokenStorage.clear();
  });

  it("renders AI Assistant chat, sends suggested prompt, displays bubbles, and supports new conversation", async () => {
    tokenStorage.setTokens("acc", "ref");
    const user = userEvent.setup();

    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(ADMIN_USER);
    vi.spyOn(apiClient, "getUnreadNotificationCount").mockResolvedValue({ unread_count: 0 });
    vi.spyOn(apiClient, "listBranches").mockResolvedValue({
      items: [],
      total: 0,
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
    vi.spyOn(apiClient, "getAiAvailability").mockResolvedValue({
      ai_enabled: true,
      chat_available: true,
      status_message: "Ollama is online and model 'llama3.1:8b' is available.",
    });
    vi.spyOn(apiClient, "listAiPrompts").mockResolvedValue([
      {
        intent: "pending_tasks_today",
        label: "Pending tasks today",
        prompt: "How many tasks are pending today?",
        category: "Tasks",
      },
    ]);
    vi.spyOn(apiClient, "listAiConversations").mockResolvedValue([]);
    const sendSpy = vi.spyOn(apiClient, "sendAiChat").mockResolvedValue({
      conversation: {
        id: "conv-1",
        title: "How many tasks are pending today?",
        created_at: "2026-12-03T08:00:00Z",
        updated_at: "2026-12-03T08:00:05Z",
        message_count: 2,
        last_message_preview: "There are 4 tasks pending today.",
      },
      user_message: {
        id: "m-1",
        conversation_id: "conv-1",
        role: "user",
        content: "How many tasks are pending today?",
        intent_key: "pending_tasks_today",
        model_name: null,
        context_summary: null,
        created_at: "2026-12-03T08:00:00Z",
      },
      assistant_message: {
        id: "m-2",
        conversation_id: "conv-1",
        role: "assistant",
        content: "There are 4 tasks pending today across active showrooms.",
        intent_key: "pending_tasks_today",
        model_name: "llama3.1:8b",
        context_summary: { intent: "pending_tasks_today" },
        created_at: "2026-12-03T08:00:05Z",
      },
      intent_used: "pending_tasks_today",
      scope_label: "Enterprise Organization Scope",
      data_snapshot: {},
    });

    render(
      <MemoryRouter initialEntries={["/ai-assistant"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("Local AI Operations Assistant")).toBeInTheDocument();
    await user.click(await screen.findByRole("button", { name: /Pending tasks today/i }));

    expect(sendSpy).toHaveBeenCalledTimes(1);
    expect(
      await screen.findByText(/There are 4 tasks pending today across active showrooms./i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Enterprise Organization Scope/i)).toBeInTheDocument();

    // Clicking New Conversation clears message thread and restores suggested prompts
    await user.click(screen.getByRole("button", { name: /New Conversation/i }));
    expect(await screen.findByText(/Suggested Prompts/i)).toBeInTheDocument();
  });

  it("shows clear offline error banner when Ollama is unreachable", async () => {
    tokenStorage.setTokens("acc", "ref");
    const user = userEvent.setup();

    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
    vi.spyOn(apiClient, "getUnreadNotificationCount").mockResolvedValue({ unread_count: 0 });
    vi.spyOn(apiClient, "getAiAvailability").mockResolvedValue({
      ai_enabled: true,
      chat_available: false,
      status_message: "Local Ollama runtime is offline or unreachable at http://localhost:11434.",
    });
    vi.spyOn(apiClient, "listAiPrompts").mockResolvedValue([]);
    vi.spyOn(apiClient, "listAiConversations").mockResolvedValue([]);
    vi.spyOn(apiClient, "sendAiChat").mockRejectedValue(
      new ApiError(503, "Local AI service (Ollama) is offline or timed out.")
    );

    render(
      <MemoryRouter initialEntries={["/ai-assistant"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText(/Local AI Service Offline or Unavailable/i)).toBeInTheDocument();
    const input = screen.getByLabelText("Ask AI Assistant");
    await user.type(input, "How many tasks are pending today?");
    await user.click(screen.getByRole("button", { name: /Send/i }));

    expect(
      (await screen.findAllByText(/Local AI service \(Ollama\) is offline or timed out/i)).length
    ).toBeGreaterThan(0);
  });

  it("allows Super Admin to inspect Ollama status & test connection, and restricts employees", async () => {
    tokenStorage.setTokens("acc", "ref");
    const user = userEvent.setup();

    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(ADMIN_USER);
    vi.spyOn(apiClient, "getUnreadNotificationCount").mockResolvedValue({ unread_count: 0 });
    vi.spyOn(apiClient, "getAiAdminStatus").mockResolvedValue({
      ai_enabled: true,
      ollama_reachable: true,
      ollama_base_url: "http://localhost:11434",
      configured_model: "llama3.1:8b",
      model_available: true,
      installed_models: ["llama3.1:8b"],
      timeout_seconds: 60,
      status_message: "Ollama is online and model 'llama3.1:8b' is available.",
      checked_at: "2026-12-03T08:00:00Z",
    });
    const testSpy = vi.spyOn(apiClient, "testAiConnection").mockResolvedValue({
      ai_enabled: true,
      ollama_reachable: true,
      ollama_base_url: "http://localhost:11434",
      configured_model: "llama3.1:8b",
      model_available: true,
      installed_models: ["llama3.1:8b"],
      timeout_seconds: 60,
      status_message: "Ollama is online and model 'llama3.1:8b' is available.",
      checked_at: "2026-12-03T08:01:00Z",
    });

    render(
      <MemoryRouter initialEntries={["/ai-settings"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText("AI & Local Ollama Configuration")).toBeInTheDocument();
    expect((await screen.findAllByText("llama3.1:8b")).length).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: /Test Ollama Connection/i }));
    expect(testSpy).toHaveBeenCalledTimes(1);

    cleanup();
    vi.restoreAllMocks();
    tokenStorage.setTokens("acc", "ref");
    vi.spyOn(apiClient, "getCurrentUser").mockResolvedValue(EMPLOYEE_USER);
    vi.spyOn(apiClient, "getUnreadNotificationCount").mockResolvedValue({ unread_count: 0 });
    const blockedStatusSpy = vi.spyOn(apiClient, "getAiAdminStatus");

    render(
      <MemoryRouter initialEntries={["/ai-settings"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText(/Access Restricted/i)).toBeInTheDocument();
    expect(blockedStatusSpy).not.toHaveBeenCalled();
  });
});
