import { useCallback, useEffect, useState } from "react";
import { Bell, CheckCheck, Settings, ShieldAlert } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import { PageHeader } from "../components/ui/PageHeader";
import { Pagination } from "../components/ui/Pagination";
import type {
  NotificationCategory,
  NotificationOut,
  NotificationPreferenceOut,
} from "../types/automation";

interface NotificationsPageProps {
  initialTab?: "inbox" | "preferences";
}

export function NotificationsPage({ initialTab = "inbox" }: NotificationsPageProps) {
  const [tab, setTab] = useState<"inbox" | "preferences">(initialTab);
  const [items, setItems] = useState<NotificationOut[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [categoryFilter, setCategoryFilter] = useState<NotificationCategory | "">("");
  const [readFilter, setReadFilter] = useState<"" | "unread" | "read">("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [prefs, setPrefs] = useState<NotificationPreferenceOut | null>(null);
  const [prefSaving, setPrefSaving] = useState(false);
  const [prefSavedMsg, setPrefSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.listNotifications({
        category: categoryFilter || undefined,
        is_read: readFilter === "" ? undefined : readFilter === "read",
        page,
        page_size: 15,
      });
      setItems(res.items);
      setTotal(res.total);
      setTotalPages(Math.max(1, res.total_pages));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load notifications.");
    } finally {
      setLoading(false);
    }
  }, [categoryFilter, page, readFilter]);

  const loadPreferences = useCallback(async () => {
    try {
      const p = await apiClient.getNotificationPreferences();
      setPrefs(p);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load notification preferences.");
    }
  }, []);

  useEffect(() => {
    void loadNotifications();
  }, [loadNotifications]);

  useEffect(() => {
    if (tab === "preferences" && !prefs) {
      void loadPreferences();
    }
  }, [loadPreferences, prefs, tab]);

  async function handleMarkRead(id: string) {
    try {
      const updated = await apiClient.markNotificationRead(id);
      setItems((prev) => prev.map((n) => (n.id === id ? updated : n)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to update notification.");
    }
  }

  async function handleMarkAllRead() {
    try {
      await apiClient.markAllNotificationsRead();
      await loadNotifications();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to mark notifications read.");
    }
  }

  async function handleTogglePreference(
    field: keyof Omit<NotificationPreferenceOut, "id" | "user_id" | "updated_at">,
    val: boolean
  ) {
    if (!prefs) return;
    setPrefSaving(true);
    setPrefSavedMsg(null);
    try {
      const updated = await apiClient.updateNotificationPreferences({ [field]: val });
      setPrefs(updated);
      setPrefSavedMsg("Notification preferences saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save preferences.");
    } finally {
      setPrefSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Bell}
        title="Notifications & Preferences"
        subtitle="Stay updated on task assignments, verification decisions, daily checklists, FMS handoffs, and SLA alerts."
        action={
          tab === "inbox" && (
            <button
              type="button"
              onClick={() => void handleMarkAllRead()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#477A65] bg-white px-3.5 py-2 text-xs font-medium text-[#477A65] hover:bg-[#477A65]/5"
            >
              <CheckCheck className="h-4 w-4" />
              Mark All Read
            </button>
          )
        }
      />

      <div className="flex flex-wrap gap-2 border-b border-[#E8ECE9] pb-3">
        <button
          type="button"
          onClick={() => setTab("inbox")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium ${
            tab === "inbox"
              ? "bg-[#477A65] text-white"
              : "border border-[#E8ECE9] bg-white text-[#252B28]"
          }`}
        >
          <Bell className="h-3.5 w-3.5" />
          Notification Inbox & History
        </button>
        <button
          type="button"
          onClick={() => setTab("preferences")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium ${
            tab === "preferences"
              ? "bg-[#477A65] text-white"
              : "border border-[#E8ECE9] bg-white text-[#252B28]"
          }`}
        >
          <Settings className="h-3.5 w-3.5" />
          Notification Preferences
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {tab === "inbox" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3 rounded-xl border border-[#E8ECE9] bg-white p-4 shadow-xs">
            <select
              aria-label="Filter notifications by category"
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value as NotificationCategory | "");
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
            >
              <option value="">All Categories</option>
              <option value="tasks">Tasks</option>
              <option value="checklists">Checklists</option>
              <option value="verification">Verification</option>
              <option value="fms">FMS Workflows</option>
              <option value="escalation">Escalations</option>
              <option value="system">System</option>
            </select>

            <select
              aria-label="Filter notifications by read status"
              value={readFilter}
              onChange={(e) => {
                setReadFilter(e.target.value as "" | "unread" | "read");
                setPage(1);
              }}
              className="rounded-lg border border-[#E8ECE9] bg-white px-3 py-2 text-xs"
            >
              <option value="">All Statuses</option>
              <option value="unread">Unread Only</option>
              <option value="read">Read Only</option>
            </select>
          </div>

          <div className="overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-xs">
            <div className="divide-y divide-[#E8ECE9]">
              {loading ? (
                <p className="p-8 text-center text-xs text-[#858D88]">Loading notifications...</p>
              ) : items.length === 0 ? (
                <p className="p-8 text-center text-xs text-[#858D88]">
                  No notifications match your filters.
                </p>
              ) : (
                items.map((n) => (
                  <div
                    key={n.id}
                    className={`flex flex-wrap items-start justify-between gap-3 px-5 py-4 text-xs ${
                      n.is_read ? "bg-white" : "bg-[#477A65]/5"
                    }`}
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-[#477A65]/10 px-2 py-0.5 text-[10px] font-semibold text-[#477A65] uppercase">
                          {n.category}
                        </span>
                        {n.is_mandatory && (
                          <span className="rounded bg-red-50 px-2 py-0.5 text-[10px] font-semibold text-red-700 uppercase">
                            Mandatory Alert
                          </span>
                        )}
                        <span className="font-semibold text-[#252B28]">{n.title}</span>
                      </div>
                      <p className="text-sm text-[#252B28]">{n.message}</p>
                      <p className="text-[11px] text-[#858D88]">
                        {new Date(n.created_at).toLocaleString()}
                        {n.read_at ? ` • Read ${new Date(n.read_at).toLocaleString()}` : ""}
                      </p>
                    </div>
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => void handleMarkRead(n.id)}
                        className="rounded-lg border border-[#477A65] bg-white px-3 py-1.5 text-xs font-medium text-[#477A65] hover:bg-[#477A65]/5"
                      >
                        Mark as Read
                      </button>
                    )}
                  </div>
                ))
              )}
            </div>
            <Pagination
              page={page}
              pageSize={15}
              total={total}
              totalPages={totalPages}
              onPageChange={setPage}
            />
          </div>
        </div>
      )}

      {tab === "preferences" && prefs && (
        <div className="space-y-4 rounded-xl border border-[#E8ECE9] bg-white p-6 shadow-xs">
          <div className="flex items-start gap-2 rounded-lg border border-[#C5A45B]/40 bg-[#C5A45B]/5 p-3 text-xs text-[#252B28]">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#C5A45B]" />
            <span>
              Critical operational notifications (overdue SLA escalations, rejected submissions, and security alerts) always remain delivered in-app and cannot be disabled.
            </span>
          </div>

          {prefSavedMsg && (
            <div className="rounded-lg border border-[#477A65]/30 bg-[#477A65]/10 px-3 py-2 text-xs text-[#477A65]">
              {prefSavedMsg}
            </div>
          )}

          <div className="divide-y divide-[#E8ECE9] text-sm">
            {(
              [
                {
                  key: "email_enabled",
                  label: "Email Notifications",
                  desc: "Receive optional emails when SMTP is configured by an administrator.",
                },
                {
                  key: "notify_task_events",
                  label: "Task Assignment & Delegation Events",
                  desc: "Alerts for newly assigned, delegated, or reassigned tasks.",
                },
                {
                  key: "notify_checklist_events",
                  label: "Checklist Assignments & Pending Updates",
                  desc: "Notifications when daily checklists are generated for you.",
                },
                {
                  key: "notify_verification_events",
                  label: "Verification & Approval Outcomes",
                  desc: "Updates when submissions await verification or are approved.",
                },
                {
                  key: "notify_fms_events",
                  label: "FMS Stage Handoffs & Flow Events",
                  desc: "Alerts when repair, hallmarking, bridal, or transfer stages advance to you.",
                },
                {
                  key: "notify_reminders",
                  label: "Upcoming Deadline Reminders",
                  desc: "Scheduled reminders ahead of task and FMS SLA deadlines.",
                },
              ] as const
            ).map((item) => (
              <label
                key={item.key}
                className="flex cursor-pointer items-center justify-between gap-4 py-3.5"
              >
                <div>
                  <p className="font-medium text-[#252B28]">{item.label}</p>
                  <p className="text-xs text-[#858D88]">{item.desc}</p>
                </div>
                <input
                  type="checkbox"
                  disabled={prefSaving}
                  checked={Boolean(prefs[item.key])}
                  onChange={(e) => void handleTogglePreference(item.key, e.target.checked)}
                  className="h-4 w-4 accent-[#477A65]"
                />
              </label>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

