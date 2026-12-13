import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Bot,
  Loader2,
  MessageSquarePlus,
  Send,
  ShieldCheck,
  Trash2,
  User,
} from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type {
  AiAvailabilityOut,
  AiConversationSummaryOut,
  AiMessageOut,
  AiPromptSuggestionOut,
  AiQueryIntent,
} from "../types/ai";
import type { BranchOut, DepartmentOut } from "../types/organization";

export function AiAssistantPage() {
  const { user } = useAuth();
  const isEmployee = user?.role.code === "employee";
  const canFilterBranch =
    user?.role.code === "super_admin" ||
    user?.role.code === "admin" ||
    user?.role.code === "branch_manager";

  const [availability, setAvailability] = useState<AiAvailabilityOut | null>(null);
  const [prompts, setPrompts] = useState<AiPromptSuggestionOut[]>([]);
  const [conversations, setConversations] = useState<AiConversationSummaryOut[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<AiMessageOut[]>([]);
  const [branches, setBranches] = useState<BranchOut[]>([]);
  const [departments, setDepartments] = useState<DepartmentOut[]>([]);

  const [selectedBranchId, setSelectedBranchId] = useState<string>("");
  const [selectedDepartmentId, setSelectedDepartmentId] = useState<string>("");
  const [inputText, setInputText] = useState("");
  const [loadingInit, setLoadingInit] = useState(true);
  const [loadingThread, setLoadingThread] = useState(false);
  const [sending, setSending] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [scopeBanner, setScopeBanner] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadInitial() {
      setLoadingInit(true);
      try {
        const [avail, suggested, convs] = await Promise.all([
          apiClient.getAiAvailability(),
          apiClient.listAiPrompts(),
          apiClient.listAiConversations(),
        ]);
        if (!active) return;
        setAvailability(avail);
        setPrompts(suggested);
        setConversations(convs);

        if (!isEmployee) {
          const [branchResp, deptResp] = await Promise.all([
            canFilterBranch ? apiClient.listBranches({ page: 1, page_size: 100 }) : null,
            apiClient.listDepartments({ page: 1, page_size: 100 }),
          ]);
          if (!active) return;
          if (branchResp) setBranches(branchResp.items);
          setDepartments(deptResp.items);
        }
      } catch (err) {
        if (!active) return;
        setErrorMessage(
          err instanceof Error ? err.message : "Unable to load AI Assistant workspace."
        );
      } finally {
        if (active) setLoadingInit(false);
      }
    }
    void loadInitial();
    return () => {
      active = false;
    };
  }, [canFilterBranch, isEmployee]);

  async function selectConversation(conversationId: string) {
    setErrorMessage(null);
    setLoadingThread(true);
    try {
      const detail = await apiClient.getAiConversation(conversationId);
      setActiveConversationId(detail.id);
      setMessages(detail.messages);
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to load conversation.");
    } finally {
      setLoadingThread(false);
    }
  }

  function startNewConversation() {
    setActiveConversationId(null);
    setMessages([]);
    setErrorMessage(null);
    setScopeBanner(null);
  }

  async function handleDeleteConversation(conversationId: string) {
    setErrorMessage(null);
    try {
      await apiClient.deleteAiConversation(conversationId);
      setConversations((prev) => prev.filter((item) => item.id !== conversationId));
      if (activeConversationId === conversationId) {
        startNewConversation();
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Unable to delete conversation.");
    }
  }

  async function sendPrompt(promptText: string, intentHint?: AiQueryIntent) {
    const trimmed = promptText.trim();
    if (!trimmed || sending) return;

    setErrorMessage(null);
    setSending(true);
    try {
      const resp = await apiClient.sendAiChat({
        conversation_id: activeConversationId,
        message: trimmed,
        intent_hint: intentHint,
        branch_id: selectedBranchId || null,
        department_id: selectedDepartmentId || null,
      });
      setActiveConversationId(resp.conversation.id);
      setScopeBanner(resp.scope_label);
      setMessages((prev) => [...prev, resp.user_message, resp.assistant_message]);
      setConversations((prev) => {
        const remaining = prev.filter((c) => c.id !== resp.conversation.id);
        return [resp.conversation, ...remaining];
      });
      setInputText("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 503) {
        setErrorMessage(err.message);
        setAvailability((prev) =>
          prev ? { ...prev, chat_available: false, status_message: err.message } : null
        );
      } else {
        setErrorMessage(
          err instanceof Error ? err.message : "Unable to process AI Assistant inquiry."
        );
      }
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#252B28]">Local AI Operations Assistant</h2>
          <p className="mt-1 text-sm text-[#858D88]">
            Read-only operational insights powered locally by Ollama using authorized PostgreSQL records.
          </p>
        </div>
        <div className="inline-flex items-center gap-2 rounded-lg border border-[#E8ECE9] bg-white px-3 py-1.5 text-xs font-medium text-[#252B28]">
          <ShieldCheck className="h-4 w-4 text-[#477A65]" />
          <span>Read-Only · Role Scoped ({user?.role.name})</span>
        </div>
      </div>

      {availability && !availability.chat_available && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-[#C5A45B]/50 bg-[#C5A45B]/10 p-4 text-sm text-[#252B28]"
        >
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#9c7d35]" />
          <div>
            <p className="font-semibold">Local AI Service Offline or Unavailable</p>
            <p className="mt-0.5 text-xs text-[#252B28]/80">{availability.status_message}</p>
          </div>
        </div>
      )}

      {errorMessage && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-[#C0564B]/40 bg-[#C0564B]/10 p-4 text-sm text-[#8c362d]"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <p>{errorMessage}</p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-12">
        {/* Conversation History Sidebar */}
        <aside className="rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs lg:col-span-4 xl:col-span-3">
          <button
            type="button"
            onClick={startNewConversation}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#477A65] px-3 py-2 text-sm font-medium text-white hover:bg-[#3b6755]"
          >
            <MessageSquarePlus className="h-4 w-4" />
            New Conversation
          </button>

          {!isEmployee && (
            <div className="mt-4 space-y-2 border-t border-[#E8ECE9] pt-3">
              <p className="text-xs font-semibold tracking-wide text-[#858D88] uppercase">
                Optional Query Scope
              </p>
              {canFilterBranch && (
                <select
                  aria-label="Filter AI scope by branch"
                  value={selectedBranchId}
                  onChange={(e) => setSelectedBranchId(e.target.value)}
                  className="w-full rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] px-2.5 py-1.5 text-xs text-[#252B28]"
                >
                  <option value="">All Accessible Branches</option>
                  {branches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              )}
              <select
                aria-label="Filter AI scope by department"
                value={selectedDepartmentId}
                onChange={(e) => setSelectedDepartmentId(e.target.value)}
                className="w-full rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] px-2.5 py-1.5 text-xs text-[#252B28]"
              >
                <option value="">All Accessible Departments</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="mt-4 border-t border-[#E8ECE9] pt-3">
            <p className="mb-2 text-xs font-semibold tracking-wide text-[#858D88] uppercase">
              Conversation History
            </p>
            {loadingInit ? (
              <p className="py-4 text-xs text-[#858D88]">Loading conversations...</p>
            ) : conversations.length === 0 ? (
              <p className="py-4 text-xs text-[#858D88]">
                No saved conversations yet. Start asking a question.
              </p>
            ) : (
              <ul className="max-h-80 space-y-1.5 overflow-y-auto">
                {conversations.map((conv) => {
                  const isActive = conv.id === activeConversationId;
                  return (
                    <li
                      key={conv.id}
                      className={`flex items-center justify-between gap-2 rounded-lg border px-2.5 py-2 text-xs ${
                        isActive
                          ? "border-[#477A65] bg-[#477A65]/10 text-[#252B28]"
                          : "border-[#E8ECE9] bg-[#F7F8F6]/60 text-[#252B28] hover:bg-[#F7F8F6]"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => void selectConversation(conv.id)}
                        className="min-w-0 flex-1 text-left"
                      >
                        <p className="truncate font-medium">{conv.title}</p>
                        <p className="mt-0.5 text-[11px] text-[#858D88]">
                          {conv.message_count} message{conv.message_count === 1 ? "" : "s"}
                        </p>
                      </button>
                      <button
                        type="button"
                        aria-label={`Delete conversation ${conv.title}`}
                        onClick={() => void handleDeleteConversation(conv.id)}
                        className="rounded p-1 text-[#858D88] hover:bg-white hover:text-[#C0564B]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </aside>

        {/* Main Chat Pane */}
        <section className="flex min-h-[540px] flex-col rounded-xl border border-[#E8ECE9] bg-white shadow-xs lg:col-span-8 xl:col-span-9">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E8ECE9] px-5 py-3">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#477A65]/10 text-[#477A65]">
                <Bot className="h-4 w-4" />
              </div>
              <div>
                <p className="text-sm font-semibold text-[#252B28]">Operations Intelligence Chat</p>
                <p className="text-xs text-[#858D88]">
                  {scopeBanner ? `Active Data Scope: ${scopeBanner}` : "Backed by live RBAC-scoped reports"}
                </p>
              </div>
            </div>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {loadingThread ? (
              <div className="flex items-center justify-center py-16 text-sm text-[#858D88]">
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Loading conversation history...
              </div>
            ) : messages.length === 0 ? (
              <div className="space-y-4 py-4">
                <div className="rounded-xl border border-[#E8ECE9] bg-[#F7F8F6] p-4">
                  <p className="text-sm font-medium text-[#252B28]">
                    Ask operational questions about your organization
                  </p>
                  <p className="mt-1 text-xs text-[#858D88]">
                    Choose a suggested prompt below or ask your own question. Your conversation
                    stays scoped to your assigned permissions and is strictly read-only.
                  </p>
                </div>

                <div>
                  <p className="mb-2 text-xs font-semibold tracking-wide text-[#858D88] uppercase">
                    Suggested Prompts
                  </p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {prompts.map((item) => (
                      <button
                        key={item.label}
                        type="button"
                        disabled={sending}
                        onClick={() => void sendPrompt(item.prompt, item.intent)}
                        className="rounded-lg border border-[#E8ECE9] bg-white p-3 text-left transition-colors hover:border-[#477A65] hover:bg-[#F7F8F6] disabled:opacity-50"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-[#477A65]">{item.label}</span>
                          <span className="rounded bg-[#F7F8F6] px-1.5 py-0.5 text-[10px] font-medium text-[#858D88]">
                            {item.category}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-[#252B28]">{item.prompt}</p>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              messages.map((msg) => {
                const isUser = msg.role === "user";
                return (
                  <div
                    key={msg.id}
                    className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                  >
                    {!isUser && (
                      <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#477A65]/15 text-[#477A65]">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}
                    <div
                      className={`max-w-[82%] rounded-xl px-4 py-3 text-sm ${
                        isUser
                          ? "bg-[#477A65] text-white"
                          : "border border-[#E8ECE9] bg-[#F7F8F6] text-[#252B28]"
                      }`}
                    >
                      <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                      {!isUser && (msg.model_name || msg.intent_key) && (
                        <div className="mt-2 flex flex-wrap gap-2 border-t border-[#E8ECE9] pt-1.5 text-[11px] text-[#858D88]">
                          {msg.model_name && <span>Model: {msg.model_name}</span>}
                          {msg.intent_key && <span>· Data Source: {msg.intent_key}</span>}
                        </div>
                      )}
                    </div>
                    {isUser && (
                      <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#C5A45B]/20 text-[#8a6d29]">
                        <User className="h-4 w-4" />
                      </div>
                    )}
                  </div>
                );
              })
            )}

            {sending && (
              <div className="flex items-center gap-2 text-xs text-[#858D88]">
                <Loader2 className="h-4 w-4 animate-spin text-[#477A65]" />
                <span>Analyzing authorized operational data with local Ollama model...</span>
              </div>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendPrompt(inputText);
            }}
            className="border-t border-[#E8ECE9] p-4"
          >
            <div className="flex items-center gap-2">
              <input
                type="text"
                aria-label="Ask AI Assistant"
                placeholder="Ask a question about tasks, checklists, overdue bottlenecks, FMS flows, or summaries..."
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                disabled={sending}
                className="flex-1 rounded-lg border border-[#E8ECE9] bg-[#F7F8F6] px-3.5 py-2.5 text-sm text-[#252B28] placeholder:text-[#858D88] focus:border-[#477A65] focus:bg-white focus:outline-none"
              />
              <button
                type="submit"
                disabled={sending || !inputText.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#477A65] px-4 py-2.5 text-sm font-medium text-white hover:bg-[#3b6755] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
                Send
              </button>
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}
