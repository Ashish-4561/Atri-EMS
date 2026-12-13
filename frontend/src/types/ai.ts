export type AiQueryIntent =
  | "daily_operational_summary"
  | "weekly_performance_summary"
  | "monthly_management_summary"
  | "pending_tasks_today"
  | "overdue_bottlenecks"
  | "employee_assignments"
  | "branch_performance"
  | "department_workload"
  | "fms_workflows"
  | "verification_summary";

export interface AiPromptSuggestionOut {
  intent: AiQueryIntent;
  label: string;
  prompt: string;
  category: string;
}

export interface AiAvailabilityOut {
  ai_enabled: boolean;
  chat_available: boolean;
  status_message: string;
}

export interface AiAdminStatusOut {
  ai_enabled: boolean;
  ollama_reachable: boolean;
  ollama_base_url: string;
  configured_model: string;
  model_available: boolean;
  installed_models: string[];
  timeout_seconds: number;
  status_message: string;
  checked_at: string;
}

export interface AiMessageOut {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  intent_key: string | null;
  model_name: string | null;
  context_summary: Record<string, unknown> | null;
  created_at: string;
}

export interface AiConversationSummaryOut {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  last_message_preview: string | null;
}

export interface AiConversationDetailOut {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: AiMessageOut[];
}

export interface AiChatPayload {
  conversation_id?: string | null;
  message: string;
  intent_hint?: AiQueryIntent;
  branch_id?: string | null;
  department_id?: string | null;
}

export interface AiChatResponse {
  conversation: AiConversationSummaryOut;
  user_message: AiMessageOut;
  assistant_message: AiMessageOut;
  intent_used: AiQueryIntent;
  scope_label: string;
  data_snapshot: Record<string, unknown>;
}
