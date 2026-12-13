import { useCallback, useEffect, useState } from "react";
import { Bell, CheckCheck, Settings } from "lucide-react";
import { Link } from "react-router-dom";
import { apiClient } from "../../api/client";
import type { NotificationOut } from "../../types/automation";

export function NotificationBell() {
  const [unreadCount, setUnreadCount] = useState(0);
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<NotificationOut[]>([]);
  const [loading, setLoading] = useState(false);

  const loadUnreadCount = useCallback(async () => {
    try {
      const res = await apiClient.getUnreadNotificationCount();
      setUnreadCount(res.unread_count);
    } catch {
      // Optional poll failure ignored cleanly so header stays resilient
    }
  }, []);

  const loadDropdownItems = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiClient.listNotifications({ page: 1, page_size: 6 });
      setItems(res.items);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadUnreadCount();
    const timer = window.setInterval(() => {
      void loadUnreadCount();
    }, 30000);
    return () => window.clearInterval(timer);
  }, [loadUnreadCount]);

  function handleToggle() {
    const next = !open;
    setOpen(next);
    if (next) {
      void loadDropdownItems();
      void loadUnreadCount();
    }
  }

  async function handleMarkRead(id: string) {
    try {
      await apiClient.markNotificationRead(id);
      setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch {
      // Ignore transient error
    }
  }

  async function handleMarkAllRead() {
    try {
      await apiClient.markAllNotificationsRead();
      setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // Ignore transient error
    }
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={handleToggle}
        aria-label="Open notifications"
        className="relative rounded-lg border border-[#E8ECE9] bg-white p-2 text-[#252B28] transition-colors hover:bg-[#F7F8F6]"
      >
        <Bell className="h-4 w-4 text-[#477A65]" />
        {unreadCount > 0 && (
          <span
            data-testid="unread-notification-badge"
            className="absolute -top-1.5 -right-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#C5A45B] px-1 text-[10px] font-bold text-white"
          >
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-80 overflow-hidden rounded-xl border border-[#E8ECE9] bg-white shadow-lg sm:w-96">
          <div className="flex items-center justify-between border-b border-[#E8ECE9] bg-[#F7F8F6] px-4 py-2.5">
            <span className="text-xs font-semibold text-[#252B28]">
              Notifications ({unreadCount} unread)
            </span>
            <div className="flex items-center gap-2">
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={() => void handleMarkAllRead()}
                  className="inline-flex items-center gap-1 text-[11px] font-medium text-[#477A65] hover:underline"
                >
                  <CheckCheck className="h-3 w-3" />
                  Mark all read
                </button>
              )}
              <Link
                to="/notification-preferences"
                onClick={() => setOpen(false)}
                aria-label="Notification preferences"
                className="text-[#858D88] hover:text-[#252B28]"
              >
                <Settings className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>

          <div className="max-h-80 divide-y divide-[#E8ECE9] overflow-y-auto">
            {loading ? (
              <p className="p-4 text-center text-xs text-[#858D88]">Loading notifications...</p>
            ) : items.length === 0 ? (
              <p className="p-4 text-center text-xs text-[#858D88]">No notifications yet.</p>
            ) : (
              items.map((n) => (
                <div
                  key={n.id}
                  className={`px-4 py-3 text-xs ${n.is_read ? "bg-white" : "bg-[#477A65]/5"}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-semibold text-[#252B28]">{n.title}</p>
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => void handleMarkRead(n.id)}
                        className="shrink-0 text-[10px] font-medium text-[#477A65] hover:underline"
                      >
                        Mark read
                      </button>
                    )}
                  </div>
                  <p className="mt-0.5 text-[#858D88]">{n.message}</p>
                  <p className="mt-1 text-[10px] text-[#858D88]">
                    {new Date(n.created_at).toLocaleString()}
                  </p>
                </div>
              ))
            )}
          </div>

          <div className="border-t border-[#E8ECE9] bg-[#F7F8F6] px-4 py-2 text-center">
            <Link
              to="/notifications"
              onClick={() => setOpen(false)}
              className="text-xs font-medium text-[#477A65] hover:underline"
            >
              View All Notifications
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}

